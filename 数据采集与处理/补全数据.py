import csv
import time
import re
import os
import random
import chardet
import json
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException, \
    StaleElementReferenceException
from urllib.parse import urljoin, unquote, quote


class PlantCrawlerFinalFixed:
    def __init__(self, existing_data_file=None, checkpoint_file="crawler_checkpoint.json", login_credentials=None):
        print("🚀 初始化植物爬虫 (精确提取版)...")
        self.base_url = (""
                         "")
        self.driver = None
        self.wait = None
        self.existing_data_file = existing_data_file
        self.checkpoint_file = checkpoint_file
        # 🎯 修改：使用(中文名, 学名)元组进行去重
        self.existing_plants = set()  # 存储已存在植物的(中文名, 学名)元组
        self.checkpoint_data = {}  # 断点数据
        self.login_credentials = login_credentials or {
            'username': '易惜',
            'password': 'Yx200601'
        }
        self.is_logged_in = False

        # 加载检查点（如果存在）
        self.load_checkpoint()

        # 如果提供了已有数据文件，加载已有数据
        if existing_data_file and os.path.exists(existing_data_file):
            self.load_existing_data()

        self.init_driver()

        # 🎯 修改：不自动登录，只在需要时提醒用户
        print("🔑 登录提示：当遇到访问限制时，请手动登录")
        print(f"   用户名: {self.login_credentials['username']}")
        print(f"   密码: {self.login_credentials['password']}")
        print("   可以使用主菜单的选项9进行手动登录")

    def auto_login(self):
        """自动登录网站 - 已弃用，改为手动登录提醒"""
        print("⚠️  自动登录功能已禁用")
        print("🔑 请使用手动登录：")
        print(f"   用户名: {self.login_credentials['username']}")
        print(f"   密码: {self.login_credentials['password']}")
        print("   在主菜单中选择选项9进行手动登录")
        return False

    def manual_login(self):
        """手动登录（备用方法）"""
        print("\n🔑 手动登录")
        print("=" * 40)
        print("请手动完成以下步骤：")
        print("1. 浏览器会打开登录页面")
        print("2. 使用以下账号登录：")
        print(f"   用户名: {self.login_credentials['username']}")
        print(f"   密码: {self.login_credentials['password']}")
        print("3. 登录成功后，返回此窗口按Enter键继续")
        print("=" * 40)

        # 打开登录页面
        login_url = f"{self.base_url}/login"
        self.driver.get(login_url)
        time.sleep(2)

        # 等待用户手动登录
        input("请完成登录，然后按Enter键继续...")

        # 检查是否登录成功
        try:
            if '易惜' in self.driver.page_source or '退出' in self.driver.page_source:
                print("✅ 登录成功检测！")
                self.is_logged_in = True
                return True
            else:
                print("⚠️  未检测到登录成功，请重新尝试")
                return False
        except:
            print("⚠️  登录状态检查失败")
            return False

    def check_login_status(self):
        """检查登录状态 - 修改为提醒用户登录"""
        if not self.is_logged_in:
            print("⚠️  当前未登录")
            print("🔑 检测到访问限制，请先手动登录账号：")
            print(f"   用户名: {self.login_credentials['username']}")
            print(f"   密码: {self.login_credentials['password']}")
            print("\n在主菜单中选择选项9进行手动登录")
            return False
        return True

    def load_checkpoint(self):
        """加载断点检查点"""
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                    self.checkpoint_data = json.load(f)
                print(f"📂 加载检查点: {self.checkpoint_file}")
                print(f"   上次进度: {self.checkpoint_data.get('last_processed_species', '无')}")
                print(f"   已收集: {self.checkpoint_data.get('collected_count', 0)} 条数据")
                print(f"   跳过重复: {self.checkpoint_data.get('skipped_duplicates', 0)} 条")
                print(f"   处理总数: {self.checkpoint_data.get('processed_species', 0)} 个物种")
            except Exception as e:
                print(f"⚠️  加载检查点失败: {e}")
                self.checkpoint_data = {}
        else:
            print("📂 未找到检查点文件，从头开始爬取")
            self.checkpoint_data = {}

    def save_checkpoint(self, current_state):
        """保存断点检查点"""
        try:
            self.checkpoint_data.update(current_state)
            with open(self.checkpoint_file, 'w', encoding='utf-8') as f:
                json.dump(self.checkpoint_data, f, ensure_ascii=False, indent=2)
            print(f"💾 检查点已保存: {self.checkpoint_file}")
            return True
        except Exception as e:
            print(f"❌ 保存检查点失败: {e}")
            return False

    def clear_checkpoint(self):
        """清除检查点"""
        try:
            if os.path.exists(self.checkpoint_file):
                os.remove(self.checkpoint_file)
                print(f"🗑️  检查点已清除: {self.checkpoint_file}")
            self.checkpoint_data = {}
            return True
        except Exception as e:
            print(f"❌ 清除检查点失败: {e}")
            return False

    def set_manual_checkpoint(self, species_name, collected_count=0, processed_species=0):
        """手动设置断点"""
        try:
            # 🎯 修复：构建正确的URL（不带?t=z）
            encoded_name = quote(species_name)
            url = f"{self.base_url}/info/{encoded_name}"  # ✅ 移除?t=z参数

            # 确定字母
            first_letter = species_name[0].upper() if species_name else 'A'

            # 保存检查点
            self.checkpoint_data = {
                'last_processed_species': species_name,
                'collected_count': collected_count,
                'processed_species': processed_species,
                'skipped_duplicates': 0,
                'failed_count': 0,
                'current_letter': first_letter,
                'current_letter_index': ord(first_letter) - ord('A'),
                'manual_set': True,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'species_url': url
            }

            self.save_checkpoint(self.checkpoint_data)
            print(f"✅ 手动设置断点成功!")
            print(f"   物种: {species_name}")
            print(f"   已收集: {collected_count} 条数据")
            print(f"   已处理: {processed_species} 个物种")
            print(f"   起始URL: {url}")
            return True
        except Exception as e:
            print(f"❌ 手动设置断点失败: {e}")
            return False

    def detect_file_encoding(self, file_path):
        """检测文件编码"""
        try:
            # 读取文件前一部分来检测编码
            with open(file_path, 'rb') as f:
                raw_data = f.read(10000)  # 读取前10000字节
                result = chardet.detect(raw_data)
                encoding = result['encoding']
                confidence = result['confidence']

                if encoding is None:
                    encoding = 'utf-8'
                elif encoding.lower() == 'gb2312':  # gb2312是gbk的子集
                    encoding = 'gbk'
                elif encoding.lower() == 'ascii':
                    encoding = 'utf-8'

                print(f"   检测到文件编码: {encoding} (置信度: {confidence:.2f})")
                return encoding
        except Exception as e:
            print(f"   编码检测失败: {e}, 使用utf-8作为默认编码")
            return 'utf-8'

    def load_existing_data(self):
        """🔍 加载已有数据，用于去重（基于中文名+学名）"""
        try:
            print(f"📂 加载已有数据文件: {self.existing_data_file}")

            # 检测文件编码
            encoding = self.detect_file_encoding(self.existing_data_file)

            # 尝试不同编码读取文件
            encodings_to_try = [encoding, 'utf-8', 'gbk', 'gb18030', 'latin-1']

            for enc in encodings_to_try:
                try:
                    print(f"   尝试使用 {enc} 编码读取...")
                    with open(self.existing_data_file, 'r', encoding=enc) as f:
                        # 先尝试读取一行来判断是否是CSV文件
                        sample = f.readline()
                        f.seek(0)  # 重置文件指针

                        # 使用Sniffer检测分隔符
                        dialect = csv.Sniffer().sniff(sample)

                        reader = csv.DictReader(f, dialect=dialect)
                        row_count = 0

                        for row in reader:
                            chinese_name = row.get('中文名', '').strip()
                            scientific_name = row.get('学名', '').strip()
                            if chinese_name and scientific_name:
                                # 🎯 修改：使用中文名和学名作为唯一标识
                                # 这里将(中文名, 学名)作为元组存入集合
                                self.existing_plants.add((chinese_name, scientific_name))
                            row_count += 1

                        print(f"✅ 使用 {enc} 编码成功读取 {row_count} 行数据")
                        print(f"✅ 已加载 {len(self.existing_plants)} 条已有数据用于去重")
                        return

                except UnicodeDecodeError as e:
                    print(f"   {enc} 编码失败: {str(e)[:50]}")
                    continue
                except Exception as e:
                    print(f"   {enc} 编码读取失败: {str(e)[:50]}")
                    continue

            # 如果所有编码都失败，尝试最后的手段
            print("   所有编码尝试失败，使用宽松模式读取...")
            try:
                with open(self.existing_data_file, 'r', encoding='utf-8', errors='ignore') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        chinese_name = row.get('中文名', '').strip()
                        scientific_name = row.get('学名', '').strip()
                        if chinese_name and scientific_name:
                            self.existing_plants.add((chinese_name, scientific_name))
                print(f"✅ 使用宽松模式加载了 {len(self.existing_plants)} 条数据")
            except Exception as e:
                print(f"❌ 最终加载尝试失败: {e}")

        except Exception as e:
            print(f"❌ 加载已有数据失败: {e}")

    def is_duplicate(self, chinese_name, scientific_name):
        """🔍 检查是否是重复数据（基于中文名+学名）"""
        if not chinese_name or not scientific_name:
            return False

        # 🎯 检查是否在已有数据中
        # 这里检查(中文名, 学名)是否在existing_plants集合中
        return (chinese_name.strip(), scientific_name.strip()) in self.existing_plants

    def init_driver(self):
        """初始化浏览器驱动"""
        try:
            chrome_options = Options()
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--window-size=1920,1080')
            # 调试时先不启用无头模式
            # chrome_options.add_argument('--headless')

            # 添加真实UA
            chrome_options.add_argument(
                'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

            # 禁用自动化特征
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')

            # 保存登录状态（cookies）
            chrome_options.add_experimental_option("prefs", {
                "profile.default_content_setting_values.cookies": 1,
                "profile.cookie_controls_mode": 0,
                "credentials_enable_service": False,
                "profile.password_manager_enabled": False
            })

            # 使用相对路径的chromedriver
            current_dir = os.path.dirname(os.path.abspath(__file__))
            driver_path = os.path.join(current_dir, 'chromedriver.exe')

            if not os.path.exists(driver_path):
                print(f"❌ Chrome驱动未找到: {driver_path}")
                raise FileNotFoundError(f"Chrome驱动未找到: {driver_path}")

            print(f"✅ 找到Chrome驱动: {driver_path}")
            service = Service(executable_path=driver_path)

            self.driver = webdriver.Chrome(service=service, options=chrome_options)

            # 隐藏自动化特征
            self.driver.execute_cdp_cmd('Network.setUserAgentOverride', {
                "userAgent": 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            })
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            # 设置超时
            self.driver.set_page_load_timeout(30)
            self.wait = WebDriverWait(self.driver, 15)

            print("✅ 浏览器初始化成功！")

        except Exception as e:
            print(f"❌ 浏览器初始化失败: {e}")
            raise

    def is_valid_field(self, value):
        """判断字段值是否有效"""
        if value is None:
            return False

        value_str = str(value).strip()

        # 检查长度
        if len(value_str) < 2:
            return False

        # 检查无效值
        invalid_values = ['无', '暂无', '-', '--', '---', '未知', '未提及', '待补充', '待录入', '空白', '无记录', '地：',
                          '：']
        if value_str.lower() in [v.lower() for v in invalid_values]:
            return False

        # 检查是否全是标点符号
        if re.match(r'^[\s\.,，。;；:：!！?？\-—_\'\"、]*$', value_str):
            return False

        # 检查是否包含有效内容
        if not re.search(r'[\u4e00-\u9fffA-Za-z0-9]', value_str):
            return False

        return True

    def safe_get(self, url, max_retries=3):
        """安全的页面访问"""
        for attempt in range(max_retries):
            try:
                print(f"   尝试 {attempt + 1}/{max_retries}: {url[:80]}...")
                time.sleep(random.uniform(2, 4))

                self.driver.get(url)
                time.sleep(random.uniform(2, 3))

                # 🎯 修复：检查页面类型，如果是带?t=z的错误页面，自动重定向
                current_url = self.driver.current_url
                if '?t=z' in current_url:
                    print(f"   ⚠️  检测到错误页面类型，尝试切换到正确页面...")
                    # 移除?t=z参数
                    correct_url = current_url.split('?')[0]
                    self.driver.get(correct_url)
                    time.sleep(random.uniform(2, 3))

                # 检查是否触发了访问限制
                page_source = self.driver.page_source
                if "今日匿名访问次数已超" in page_source or "访问次数" in page_source or "超限" in page_source:
                    print(f"\n⚠️  检测到访问限制!")
                    print("🔑 请先手动登录账号：")
                    print(f"   用户名: {self.login_credentials['username']}")
                    print(f"   密码: {self.login_credentials['password']}")
                    print("\n请完成以下步骤：")
                    print("1. 在主菜单中选择选项9进行手动登录")
                    print("2. 登录成功后，重新开始爬取")
                    print(f"   当前URL: {self.driver.current_url}")
                    print(f"   当前物种: {url.split('/')[-1]}")

                    input("\n按Enter键返回主菜单...")
                    return False, url

                # 检查页面是否有内容
                body_text = self.driver.find_element(By.TAG_NAME, "body").text.strip()
                if len(body_text) > 10:
                    return True, self.driver.current_url
                else:
                    print(f"   ⚠️  页面内容过少")

            except TimeoutException:
                print(f"   ⏱️  超时，重试 {attempt + 1}/{max_retries}")
                time.sleep(3)
            except Exception as e:
                error_msg = str(e)[:50]
                print(f"   ❌ 错误: {error_msg}，重试 {attempt + 1}/{max_retries}")

                # 如果是访问限制错误，提醒用户登录
                if "匿名访问" in error_msg or "访问次数" in error_msg:
                    print(f"\n⚠️  检测到访问限制!")
                    print("🔑 请先手动登录账号：")
                    print(f"   用户名: {self.login_credentials['username']}")
                    print(f"   密码: {self.login_credentials['password']}")
                    print("\n请完成以下步骤：")
                    print("1. 在主菜单中选择选项9进行手动登录")
                    print("2. 登录成功后，重新开始爬取")
                    input("\n按Enter键返回主菜单...")
                    return False, url
                else:
                    time.sleep(2)

        return False, url

    def extract_aliases_from_infomore(self, infomore_div):
        """从infomore div中提取所有别名"""
        aliases = []

        try:
            # 方法1: 查找包含"俗名："或"别名："的div，然后提取所有<a>标签
            divs = infomore_div.find_elements(By.CSS_SELECTOR, "div")

            for div in divs:
                div_text = div.text.strip()

                # 检查是否包含"俗名："或"别名："
                if '俗名：' in div_text or '别名：' in div_text:
                    # 提取该div下所有<a>标签的文本
                    a_tags = div.find_elements(By.CSS_SELECTOR, "a")

                    for a_tag in a_tags:
                        alias_text = a_tag.text.strip()
                        if alias_text and self.is_valid_field(alias_text):
                            aliases.append(alias_text)

                    # 如果当前div下没有<a>标签，尝试查找同级或下级的<a>标签
                    if not a_tags:
                        # 查找兄弟元素中的<a>标签
                        following_a_tags = div.find_elements(By.XPATH, "following-sibling::a")
                        for a_tag in following_a_tags:
                            alias_text = a_tag.text.strip()
                            if alias_text and self.is_valid_field(alias_text):
                                aliases.append(alias_text)

                    break  # 找到别名部分后停止

            # 方法2: 如果没有找到明确的"俗名："文本，提取所有<a>标签并检查父元素文本
            if not aliases:
                all_a_tags = infomore_div.find_elements(By.CSS_SELECTOR, "a")

                for a_tag in all_a_tags:
                    try:
                        alias_text = a_tag.text.strip()
                        if alias_text and self.is_valid_field(alias_text):
                            # 检查父元素的文本是否包含"俗名"或"别名"
                            parent_text = a_tag.find_element(By.XPATH, "..").text
                            if '俗名' in parent_text or '别名' in parent_text:
                                aliases.append(alias_text)
                    except:
                        continue

        except Exception as e:
            print(f"   提取别名时出错: {e}")

        return aliases

    def extract_species_info(self, scientific_name, skip_duplicate_check=False):
        """提取物种信息 - 精确提取濒危等级（基于HTML结构）
        skip_duplicate_check: 是否跳过重复检查（用于测试模式）"""
        plant_data = {
            '中文名': '',
            '学名': scientific_name,
            '科属': '',
            '别名': '',
            '濒危等级': '',
            '生活型': '',
            '茎特征': '',
            '枝特征': '',
            '叶特征': '',
            '花特征': '',
            '果特征': '',
            '分布': '',
            '生境': '',
            '物候': '',
            '花观赏期': '',
            '果观赏期': '',
            '叶观赏期': '',
            '页面URL': self.driver.current_url,
            '状态': '失败'
        }

        try:
            # 等待页面加载
            time.sleep(2)

            # 1. 提取中文名 - 只从infocname类中提取
            print("   🔍 提取中文名...")

            try:
                chinese_name_elements = self.driver.find_elements(By.CSS_SELECTOR, ".infocname")

                if chinese_name_elements:
                    for element in chinese_name_elements:
                        chinese_name = element.text.strip()
                        if chinese_name:  # 只要有内容就使用
                            plant_data['中文名'] = chinese_name
                            print(f"   从infocname找到中文名: '{chinese_name}'")
                            break
                        else:
                            print(f"   infocname元素存在但内容为空")
                else:
                    print(f"   未找到infocname元素")

            except Exception as e:
                print(f"   infocname提取失败: {e}")

            # 🎯 修改：在提取科属信息之前检查重复（只有在skip_duplicate_check=False时才检查）
            chinese_name = plant_data['中文名']
            if chinese_name and not skip_duplicate_check and self.is_duplicate(chinese_name, scientific_name):
                print(f"   ⚠️  重复数据，跳过: '{chinese_name}' ({scientific_name})")
                plant_data['状态'] = '重复数据，跳过'
                return plant_data

            # 2. 提取科属信息
            print("   🔍 提取科属信息...")

            try:
                syslink_elements = self.driver.find_elements(By.CSS_SELECTOR, "#spsyslink.infosyslink")

                if not syslink_elements:
                    syslink_elements = self.driver.find_elements(By.CSS_SELECTOR, ".infosyslink")

                for element in syslink_elements:
                    text = element.text.strip()
                    if text and '>>' in text:
                        print(f"   找到分类路径: {text}")

                        # 提取科和属
                        parts = text.split('>>')
                        parts = [p.strip() for p in parts if p.strip()]

                        family = ''
                        genus = ''

                        for part in parts:
                            # 提取科名
                            if '科' in part:
                                family_match = re.search(r'([\u4e00-\u9fff]+科)', part)
                                if family_match:
                                    family = family_match.group(1)

                            # 提取属名
                            if '属' in part:
                                genus_match = re.search(r'([\u4e00-\u9fff]+属)', part)
                                if genus_match:
                                    genus = genus_match.group(1)

                        if family and genus:
                            plant_data['科属'] = f"{family} {genus}"
                            print(f"   找到科属: {plant_data['科属']}")
                        elif family:
                            plant_data['科属'] = family
                            print(f"   找到科: {family}")
                        elif genus:
                            plant_data['科属'] = genus
                            print(f"   找到属: {genus}")

                        break
            except Exception as e:
                print(f"   分类路径提取失败: {e}")

            # 3. 提取别名信息 - 修复版：获取所有别名
            print("   🔍 提取别名信息...")

            all_aliases = []

            try:
                # 方法1: 通过infomore类提取
                infomore_divs = self.driver.find_elements(By.CSS_SELECTOR, ".infomore")

                for infomore_div in infomore_divs:
                    aliases = self.extract_aliases_from_infomore(infomore_div)
                    if aliases:
                        all_aliases.extend(aliases)
                        print(f"   从infomore找到 {len(aliases)} 个别名: {aliases}")
                        break  # 找到别名后就停止

                # 方法2: 如果infomore没找到，查找包含"俗名："的div
                if not all_aliases:
                    alias_divs = self.driver.find_elements(By.XPATH, "//div[contains(text(), '俗名：')]")

                    for div in alias_divs:
                        # 查找该div下的所有<a>标签
                        a_tags = div.find_elements(By.CSS_SELECTOR, "a")
                        if not a_tags:
                            # 如果没有直接的<a>标签，查找兄弟元素中的<a>标签
                            a_tags = div.find_elements(By.XPATH, "following-sibling::a")

                        for a_tag in a_tags:
                            alias_text = a_tag.text.strip()
                            if alias_text and self.is_valid_field(alias_text):
                                all_aliases.append(alias_text)

                        if all_aliases:
                            print(f"   从'俗名：'div找到 {len(all_aliases)} 个别名: {all_aliases}")
                            break

                # 方法3: 查找包含"别名："的文本
                if not all_aliases:
                    alias_text_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), '别名：')]")

                    for element in alias_text_elements:
                        # 获取整个文本
                        full_text = element.text.strip()

                        # 使用正则表达式提取别名部分
                        alias_match = re.search(r'别名：(.+)', full_text)
                        if alias_match:
                            alias_part = alias_match.group(1).strip()
                            # 分割可能的多个别名
                            alias_parts = re.split(r'[，,、\s]+', alias_part)
                            for alias in alias_parts:
                                if alias and self.is_valid_field(alias):
                                    all_aliases.append(alias)

                            if all_aliases:
                                print(f"   从文本提取到 {len(all_aliases)} 个别名: {all_aliases}")
                                break

                # 如果有多个别名，用顿号连接
                if all_aliases:
                    # 去重
                    unique_aliases = []
                    for alias in all_aliases:
                        if alias not in unique_aliases:
                            unique_aliases.append(alias)

                    plant_data['别名'] = '、'.join(unique_aliases)
                    print(f"   ✅ 找到别名: '{plant_data['别名']}'")
                else:
                    print(f"   ⚠️  未找到别名信息")

            except Exception as e:
                print(f"   别名提取失败: {e}")

            # 4. 精确提取濒危等级 - 基于HTML结构定位
            print("   🔍 精确提取濒危等级信息...")

            # 方法1：直接通过id="desc43"的span标签提取（根据你的截图）
            try:
                # 直接查找 id="desc43" 的 span 标签
                endangered_span = self.driver.find_elements(By.CSS_SELECTOR, "#desc43.desctxt")

                if endangered_span:
                    endangered_text = endangered_span[0].text.strip()
                    if endangered_text and self.is_valid_field(endangered_text):
                        plant_data['濒危等级'] = endangered_text
                        print(f"   从desc43找到濒危等级: '{endangered_text}'")
                else:
                    print(f"   未找到id=desc43的元素")
            except Exception as e:
                print(f"   desc43提取失败: {e}")

            # 方法2：如果没找到desc43，通过表格结构精确查找
            if not plant_data['濒危等级']:
                try:
                    # 查找"物种保护"模块
                    protection_tables = self.driver.find_elements(By.CSS_SELECTOR, ".t2")

                    for table in protection_tables:
                        # 查找包含"濒危等级"的表格行
                        rows = table.find_elements(By.TAG_NAME, "tr")

                        for row in rows:
                            # 查找第一列包含"濒危等级"的行
                            first_cells = row.find_elements(By.CSS_SELECTOR, "td.td1, td:first-child")

                            for cell in first_cells:
                                cell_text = cell.text.strip()
                                if '濒危等级' in cell_text:
                                    # 找到对应的第二列
                                    second_cells = row.find_elements(By.CSS_SELECTOR, "td.td2, td:nth-child(2)")

                                    if second_cells:
                                        # 在第二列中查找desctxt
                                        desctxt_elements = second_cells[0].find_elements(By.CSS_SELECTOR, ".desctxt")

                                        if desctxt_elements:
                                            endangered_text = desctxt_elements[0].text.strip()
                                            if endangered_text and self.is_valid_field(endangered_text):
                                                plant_data['濒危等级'] = endangered_text
                                                print(f"   从表格结构找到濒危等级: '{endangered_text}'")
                                                break
                                    break
                            if plant_data['濒危等级']:
                                break
                        if plant_data['濒危等级']:
                            break
                except Exception as e:
                    print(f"   表格结构提取失败: {e}")

            # 方法3：使用更精确的XPath定位
            if not plant_data['濒危等级']:
                try:
                    # 精确XPath：查找包含"濒危等级"的td，然后找同行的desctxt
                    xpath_queries = [
                        "//td[contains(., '濒危等级')]/following-sibling::td//span[@class='desctxt']",
                        "//td[span[contains(text(), '濒危等级')]]/following-sibling::td//span[@class='desctxt']",
                        "//tr[td//span[contains(text(), '濒危等级')]]/td[2]//span[@class='desctxt']"
                    ]

                    for xpath in xpath_queries:
                        endangered_elements = self.driver.find_elements(By.XPATH, xpath)

                        if endangered_elements:
                            for element in endangered_elements:
                                endangered_text = element.text.strip()
                                if endangered_text and self.is_valid_field(endangered_text):
                                    plant_data['濒危等级'] = endangered_text
                                    print(f"   通过XPath找到濒危等级: '{endangered_text}'")
                                    break

                        if plant_data['濒危等级']:
                            break
                except Exception as e:
                    print(f"   XPath提取失败: {e}")

            # 如果没有找到濒危等级，保持为空
            if not plant_data['濒危等级']:
                print(f"   ⚠️  未找到濒危等级信息，将留空")

            # 5. 提取分布信息
            print("   🔍 提取分布信息...")

            try:
                origin_rows = self.driver.find_elements(By.XPATH,
                                                        "//tr[contains(., '产地') and not(contains(., '模式产地'))]")

                if not origin_rows:
                    origin_rows = self.driver.find_elements(By.XPATH, "//tr[contains(., '产地')]")

                for row in origin_rows:
                    try:
                        cells = row.find_elements(By.TAG_NAME, "td")
                        for i, cell in enumerate(cells):
                            cell_text = cell.text.strip()
                            if '产地' in cell_text and '模式产地' not in cell_text:
                                if i + 1 < len(cells):
                                    origin_text = cells[i + 1].text.strip()
                                    if origin_text:
                                        origin_text = re.sub(r'^[：:]\s*', '', origin_text)
                                        origin_text = re.sub(r'地：', '', origin_text)
                                        if self.is_valid_field(origin_text):
                                            plant_data['分布'] = origin_text
                                            print(f"   从表格找到产地(分布): '{origin_text[:50]}...'")
                                            break
                    except:
                        continue
                    if plant_data['分布']:
                        break
            except Exception as e:
                print(f"   表格提取产地失败: {e}")

            # 6. 提取生境信息
            print("   🔍 提取生境信息...")

            try:
                habitat_rows = self.driver.find_elements(By.XPATH, "//tr[contains(., '生境')]")

                for row in habitat_rows:
                    try:
                        cells = row.find_elements(By.TAG_NAME, "td")
                        for i, cell in enumerate(cells):
                            if '生境' in cell.text:
                                if i + 1 < len(cells):
                                    habitat_text = cells[i + 1].text.strip()
                                    if habitat_text and self.is_valid_field(habitat_text):
                                        plant_data['生境'] = habitat_text
                                        print(f"   从表格找到生境: '{habitat_text[:50]}...'")
                                        break
                    except:
                        continue
                    if plant_data['生境']:
                        break
            except Exception as e:
                print(f"   表格提取生境失败: {e}")

            # 7. 提取其他信息字段
            print("   🔍 提取其他信息字段...")

            field_mappings = {
                '生活型': ['生活型', 'Life form', '习性'],
                '茎特征': ['茎', '茎特征', 'Stem', '茎干'],
                '枝特征': ['枝', '枝特征', 'Branch', '枝条'],
                '叶特征': ['叶', '叶特征', 'Leaf', '叶片', '叶子'],
                '花特征': ['花', '花特征', 'Flower', '花朵', '花序'],
                '果特征': ['果', '果特征', 'Fruit', '果实'],
                '物候': ['物候', 'Phenology', '物候期'],
                '花观赏期': ['花观赏期', 'Flowering period', '开花期'],
                '果观赏期': ['果观赏期', 'Fruiting period', '结果期'],
                '叶观赏期': ['叶观赏期', ]
            }

            try:
                tables = self.driver.find_elements(By.TAG_NAME, "table")

                for table in tables:
                    try:
                        rows = table.find_elements(By.TAG_NAME, "tr")
                        for row in rows:
                            cells = row.find_elements(By.TAG_NAME, "td")
                            if len(cells) >= 2:
                                field_name = cells[0].text.strip()
                                field_value = cells[1].text.strip()

                                if not field_name or not field_value:
                                    continue

                                for data_field, keywords in field_mappings.items():
                                    for keyword in keywords:
                                        if keyword in field_name and self.is_valid_field(field_value):
                                            if not self.is_valid_field(plant_data.get(data_field, '')):
                                                plant_data[data_field] = field_value[:500]
                                                print(f"   找到 {data_field}: '{field_value[:30]}...'")
                                            break
                    except:
                        continue
            except Exception as e:
                print(f"   表格提取其他字段失败: {e}")

            # 8. 检查必需字段和数据完整性
            print("   🔍 检查数据完整性...")

            required_fields = ['中文名', '学名', '科属']
            missing_required = []

            for field in required_fields:
                if not self.is_valid_field(plant_data.get(field, '')):
                    missing_required.append(field)

            if missing_required:
                print(f"   ❌ 缺少必需字段: {', '.join(missing_required)}")
                plant_data['状态'] = f'缺少必需字段: {", ".join(missing_required)}'
                return plant_data

            all_data_fields = [
                '中文名', '学名', '科属', '别名', '濒危等级',
                '生活型', '茎特征', '枝特征', '叶特征', '花特征',
                '果特征', '分布', '生境', '物候',
                '花观赏期', '果观赏期', '叶观赏期'
            ]

            valid_count = sum(1 for field in all_data_fields if self.is_valid_field(plant_data.get(field, '')))

            print(f"   📊 有效字段统计: {valid_count}/{len(all_data_fields)}")

            # 判断条件：必需字段齐全且有效字段不少于10个
            if valid_count >= 10:
                plant_data['状态'] = '成功'
                print(f"   ✅ 数据完整！共 {valid_count} 个有效字段")
            else:
                print(f"   ⚠️  数据不完整！只有 {valid_count} 个有效字段（需要至少10个）")
                plant_data['状态'] = f'数据不完整: {valid_count}/10有效字段'

            return plant_data

        except Exception as e:
            print(f"   ❌ 提取信息失败: {e}")
            import traceback
            traceback.print_exc()
            plant_data['状态'] = f'提取失败: {str(e)[:50]}'
            return plant_data

    def get_species_links_from_letter(self, letter='A'):
        """从字母页面获取物种链接"""
        letter_page_url = f"{self.base_url}/frps/lname/{letter}"
        print(f"📄 访问字母页面: {letter_page_url}")

        success, final_url = self.safe_get(letter_page_url)
        if not success:
            print("❌ 字母页面访问失败")
            return []

        species_links = []

        try:
            time.sleep(3)

            link_elements = self.driver.find_elements(By.TAG_NAME, "a")
            print(f"字母页面中共有 {len(link_elements)} 个链接")

            for link in link_elements:
                try:
                    href = link.get_attribute('href')

                    # 🎯 修复：先获取链接，然后清理?t=z参数
                    if href and '/info/' in href:
                        # 清理URL：移除?t=z参数
                        if '?t=z' in href:
                            href = href.split('?')[0]  # 移除?t=z参数

                        name_match = re.search(r'/info/([^/?]+)', href)
                        if name_match:
                            species_name = unquote(name_match.group(1))

                            if not any(s['scientific_name'] == species_name for s in species_links):
                                # 🎯 使用正确的URL格式（不带?t=z）
                                correct_url = f"{self.base_url}/info/{quote(species_name)}"
                                species_links.append({
                                    'scientific_name': species_name,
                                    'url': correct_url  # ✅ 使用正确的URL格式
                                })

                except StaleElementReferenceException:
                    continue
                except Exception:
                    continue

            print(f"✅ 从字母 {letter} 页面找到 {len(species_links)} 个物种链接")
            return species_links

        except Exception as e:
            print(f"❌ 获取物种链接失败: {e}")
            return []

    def get_next_batch_number(self):
        """获取下一个批次编号，自动续编，不跳号"""
        import glob

        # 查找所有批次文件
        batch_files = glob.glob("next_plant_data_batch_*.csv")

        if not batch_files:
            return 1  # 如果没有批次文件，从001开始

        # 提取所有编号
        batch_numbers = []
        for file in batch_files:
            match = re.search(r'next_plant_data_batch_(\d+)\.csv', file)
            if match:
                try:
                    batch_numbers.append(int(match.group(1)))
                except ValueError:
                    continue

        if not batch_numbers:
            return 1

        # 找到最大编号
        max_number = max(batch_numbers)

        # 检查是否存在缺失的编号
        for i in range(1, max_number + 1):
            expected_file = f"next_plant_data_batch_{i:03d}.csv"
            if not os.path.exists(expected_file):
                print(f"⚠️  发现缺失的批次文件: {expected_file}")
                print(f"   将从编号 {i} 开始续编")
                return i

        # 如果所有编号都存在，返回下一个编号
        return max_number + 1

    def crawl_batch(self, target_count=1000, batch_size=200, resume_from_checkpoint=True, start_species=None):
        """批量爬取数据 - 支持从断点继续"""
        print(f"\n🎯 开始批量爬取任务")
        print(f"   目标数量: {target_count} 条有效数据")
        print(f"   批次大小: {batch_size} 条/批次")
        if self.existing_plants:
            print(f"   将跳过 {len(self.existing_plants)} 条已有数据")
        print(f"{'=' * 60}")

        # 🎯 修改：获取下一个批次编号
        batch_num = self.get_next_batch_number()
        print(f"   当前批次编号: {batch_num:03d}")

        # 处理手动设置的起始物种
        if start_species:
            print(f"🎯 手动设置起始物种: {start_species}")
            # 🎯 修改：从检查点获取已收集数量
            collected_count = self.checkpoint_data.get('collected_count', 0) if self.checkpoint_data else 0
            processed_species = self.checkpoint_data.get('processed_species', 0) if self.checkpoint_data else 0
            skipped_duplicates = self.checkpoint_data.get('skipped_duplicates', 0) if self.checkpoint_data else 0
            failed_count = self.checkpoint_data.get('failed_count', 0) if self.checkpoint_data else 0
            current_letter = start_species[0].upper() if start_species else 'A'
            try:
                current_letter_index = ord(current_letter) - ord('A')
            except:
                current_letter_index = 0
            last_species = ''
            found_start_species = False
            print(f"   当前已收集: {collected_count} 条数据")
            print(f"   将从字母 {current_letter} 开始寻找物种")
        # 如果从检查点恢复，加载之前的进度
        elif resume_from_checkpoint and self.checkpoint_data:
            last_species = self.checkpoint_data.get('last_processed_species', '')
            collected_count = self.checkpoint_data.get('collected_count', 0)
            processed_species = self.checkpoint_data.get('processed_species', 0)
            skipped_duplicates = self.checkpoint_data.get('skipped_duplicates', 0)
            failed_count = self.checkpoint_data.get('failed_count', 0)
            current_letter = self.checkpoint_data.get('current_letter', 'A')
            current_letter_index = self.checkpoint_data.get('current_letter_index', 0)
            found_start_species = self.checkpoint_data.get('found_start_species', False)

            print(f"🔄 从检查点恢复:")
            print(f"   上次处理的物种: {last_species}")
            print(f"   当前字母: {current_letter}")
            print(f"   当前字母索引: {current_letter_index}")
            print(f"   已收集: {collected_count} 条")
            print(f"   已处理: {processed_species} 个物种")

            if self.checkpoint_data.get('manual_set', False):
                print(f"   ⚠️  这是手动设置的断点")
                resume_choice = 'y'
            else:
                resume_choice = input("是否从断点继续爬取? (y/n, 默认y): ").strip().lower()

            if resume_choice != 'n':
                print(f"✅ 从断点继续爬取...")
            else:
                print(f"🔄 从头开始爬取...")
                collected_count = 0
                processed_species = 0
                skipped_duplicates = 0
                failed_count = 0
                current_letter = 'A'
                current_letter_index = 0
                last_species = ''
                found_start_species = False
        else:
            collected_count = 0
            processed_species = 0
            skipped_duplicates = 0
            failed_count = 0
            current_letter = 'A'
            current_letter_index = 0
            last_species = ''
            found_start_species = False

        all_collected_data = []
        batch_files = []

        letters = [chr(i) for i in range(ord('A'), ord('Z') + 1)]

        # 如果从检查点恢复或手动设置起始物种，调整字母起始位置
        if (resume_from_checkpoint and self.checkpoint_data and resume_choice != 'n') or start_species:
            try:
                current_letter_index = letters.index(current_letter) if current_letter in letters else 0
            except:
                current_letter_index = 0

        # 🎯 修改：删除原来的batch_num计算逻辑

        for letter_idx in range(current_letter_index, len(letters)):
            if collected_count >= target_count:
                print(f"\n✅ 已达到目标数量 {target_count} 条，停止爬取")
                break

            letter = letters[letter_idx]

            # 如果不是从断点继续，或者找到了断点位置，才处理当前字母
            if not found_start_species or start_species:
                print(f"\n🔍 处理字母 {letter} ...")

                species_links = self.get_species_links_from_letter(letter)
                if not species_links:
                    print(f"   ⚠️  字母 {letter} 下没有找到物种链接，跳过")
                    continue

                print(f"   字母 {letter} 下有 {len(species_links)} 个物种")

                # 如果设置了起始物种，寻找起始位置
                species_start_idx = 0
                if start_species and not found_start_species:
                    for idx, species in enumerate(species_links):
                        if species['scientific_name'].lower() == start_species.lower():
                            species_start_idx = idx
                            found_start_species = True
                            print(f"   ✅ 找到起始物种: {start_species}")
                            print(f"   将从第 {species_start_idx + 1} 个物种开始")
                            break
                    if not found_start_species:
                        print(f"   ⚠️  在字母 {letter} 下未找到物种 {start_species}，跳过此字母")
                        continue
                # 如果从检查点恢复，寻找断点位置
                elif last_species and not found_start_species:
                    for idx, species in enumerate(species_links):
                        if species['scientific_name'] == last_species:
                            species_start_idx = idx + 1  # 从断点的下一个开始
                            found_start_species = True
                            print(f"   🔍 找到断点位置: {last_species}")
                            print(f"   将从第 {species_start_idx + 1} 个物种开始")
                            break

                for idx in range(species_start_idx, len(species_links)):
                    if collected_count >= target_count:
                        break

                    species_info = species_links[idx]
                    processed_species += 1

                    print(f"\n{'=' * 40}")
                    print(f"处理第 {processed_species} 个物种: {species_info['scientific_name']}")
                    # 🎯 修改：修复进度显示
                    print(f"当前进度: {collected_count} / {target_count}")
                    print(f"{'=' * 40}")

                    # 保存当前进度到检查点
                    checkpoint_state = {
                        'last_processed_species': species_info['scientific_name'],
                        'collected_count': collected_count,
                        'processed_species': processed_species,
                        'skipped_duplicates': skipped_duplicates,
                        'failed_count': failed_count,
                        'current_letter': letter,
                        'current_letter_index': letter_idx,
                        'found_start_species': found_start_species,
                        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
                    }
                    self.save_checkpoint(checkpoint_state)

                    success, final_url = self.safe_get(species_info['url'])
                    if not success:
                        print("   ❌ 物种页面访问失败")
                        failed_count += 1
                        continue

                    plant_data = self.extract_species_info(species_info['scientific_name'])

                    if plant_data:
                        status = plant_data.get('状态', '')

                        if status == '重复数据，跳过':
                            skipped_duplicates += 1
                            print(f"   ⏭️  跳过重复数据")
                            continue

                        if status == '成功':
                            print(f"   ✅ 解析成功!")
                            print(f"       中文名: '{plant_data.get('中文名', '')}'")
                            print(f"       学名: '{plant_data.get('学名', '')}'")
                            print(f"       科属: '{plant_data.get('科属', '')}'")
                            print(f"       别名: '{plant_data.get('别名', '')}'")
                            print(f"       濒危等级: '{plant_data.get('濒危等级', '')}'")

                            clean_data = {k: v for k, v in plant_data.items() if k != '状态'}
                            all_collected_data.append(clean_data)
                            collected_count += 1

                            # 每收集到一条数据就更新检查点
                            checkpoint_state['collected_count'] = collected_count
                            self.save_checkpoint(checkpoint_state)

                            # 批次保存
                            if collected_count % batch_size == 0 and collected_count > 0:
                                batch_data = all_collected_data[-batch_size:]
                                batch_filename = f"next_plant_data_batch_{batch_num:03d}.csv"
                                if self.save_batch_data(batch_data, batch_filename, batch_num):
                                    batch_files.append(batch_filename)
                                    batch_num += 1  # 批次编号递增
                        else:
                            print(f"   ❌ 解析失败: {status}")
                            failed_count += 1
                    else:
                        print(f"   ❌ 解析失败: 无数据")
                        failed_count += 1

                    if idx < len(species_links) - 1:
                        delay = random.uniform(3, 5)
                        print(f"   ⏳ 等待 {delay:.1f}秒后处理下一个...")
                        time.sleep(delay)

                print(f"\n📊 字母 {letter} 处理完成")
                print(f"   当前进度: {collected_count}/{target_count}")

        if all_collected_data and collected_count % batch_size != 0:
            last_batch_data = all_collected_data[-(collected_count % batch_size):]
            batch_filename = f"next_plant_data_batch_{batch_num:03d}.csv"
            if self.save_batch_data(last_batch_data, batch_filename, batch_num):
                batch_files.append(batch_filename)

        # 清除检查点
        self.clear_checkpoint()

        print(f"\n{'=' * 60}")
        print(f"🎉 批量爬取任务完成!")
        print(f"   处理物种总数: {processed_species}")
        print(f"   成功收集: {collected_count} 条有效数据")
        print(f"   跳过重复: {skipped_duplicates} 条数据")
        print(f"   失败数量: {failed_count} 条数据")
        print(f"   生成批次文件: {len(batch_files)} 个")

        if batch_files and self.existing_data_file:
            self.merge_batch_files(batch_files, self.existing_data_file)

        return all_collected_data

    def save_batch_data(self, batch_data, filename, batch_num):
        """保存批次数据到CSV文件"""
        if not batch_data:
            return False

        fields = [
            '中文名', '学名', '科属', '别名', '濒危等级',
            '生活型', '茎特征', '枝特征', '叶特征', '花特征',
            '果特征', '分布', '生境', '物候',
            '花观赏期', '果观赏期', '叶观赏期', '页面URL'
        ]

        try:
            with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()

                for plant in batch_data:
                    row = {field: plant.get(field, '') for field in fields}
                    writer.writerow(row)

            print(f"💾 批次 {batch_num} 保存了 {len(batch_data)} 条数据到 {filename}")
            return True

        except Exception as e:
            print(f"❌ 保存批次数据失败: {e}")
            return False

    def merge_batch_files(self, batch_files, main_file):
        """合并批次文件到主文件"""
        print(f"\n🔄 开始合并批次文件到主文件: {main_file}")

        fields = [
            '中文名', '学名', '科属', '别名', '濒危等级',
            '生活型', '茎特征', '枝特征', '叶特征', '花特征',
            '果特征', '分布', '生境', '物候',
            '花观赏期', '果观赏期', '叶观赏期', '页面URL'
        ]

        try:
            all_data = []

            if os.path.exists(main_file):
                try:
                    main_encoding = self.detect_file_encoding(main_file)
                    with open(main_file, 'r', encoding=main_encoding) as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            all_data.append(row)
                    print(f"   读取主文件: {len(all_data)} 条原有数据")
                except Exception as e:
                    print(f"   读取主文件失败: {e}，跳过原有数据")

            for batch_file in batch_files:
                if os.path.exists(batch_file):
                    try:
                        with open(batch_file, 'r', encoding='utf-8-sig') as f:
                            reader = csv.DictReader(f)
                            batch_data = list(reader)
                            all_data.extend(batch_data)
                        print(f"   读取批次文件 {batch_file}: {len(batch_data)} 条数据")
                    except Exception as e:
                        print(f"   读取批次文件 {batch_file} 失败: {e}")

            # 🎯 修改：基于中文名+学名去重
            unique_data = []
            seen = set()

            for row in all_data:
                chinese_name = row.get('中文名', '').strip()
                scientific_name = row.get('学名', '').strip()
                key = (chinese_name, scientific_name)

                if chinese_name and scientific_name and key not in seen:
                    seen.add(key)
                    unique_data.append(row)

            print(f"   去重后数据: {len(unique_data)} 条（原{len(all_data)}条）")

            with open(main_file, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(unique_data)

            print(f"✅ 成功合并数据到: {main_file}")
            print(f"   总数据量: {len(unique_data)} 条")

            delete_batches = input("\n是否删除批次文件? (y/n, 默认n): ").strip().lower()
            if delete_batches == 'y':
                for batch_file in batch_files:
                    if os.path.exists(batch_file):
                        os.remove(batch_file)
                        print(f"   删除文件: {batch_file}")
                print("✅ 所有批次文件已删除")

            return True

        except Exception as e:
            print(f"❌ 合并文件失败: {e}")
            return False

    def test_single_species(self, species_name="Abelia macrotera"):
        """测试单个物种 - 测试模式下跳过重复检查"""
        print(f"\n🔍 测试单个物种: {species_name}")
        print(f"{'=' * 60}")

        # 🎯 修复：构建正确的URL（不带?t=z）
        encoded_name = quote(species_name)
        url = f"{self.base_url}/info/{encoded_name}"  # ✅ 移除?t=z参数

        print(f"访问URL: {url}")

        success, final_url = self.safe_get(url)
        if not success:
            print("❌ 页面访问失败")
            return None

        # 🎯 修复：测试模式下跳过重复检查
        plant_data = self.extract_species_info(species_name, skip_duplicate_check=True)

        if plant_data:
            print(f"\n📋 解析结果:")
            print(f"   状态: {plant_data.get('状态', '未知')}")
            print(f"   页面URL: {plant_data.get('页面URL', '')}")

            print(f"\n   必需字段:")
            for field in ['中文名', '学名', '科属']:
                value = plant_data.get(field, '')
                status = "✅" if self.is_valid_field(value) else "❌"
                print(f"   {status} {field}: '{value}'")

            print(f"\n   别名信息:")
            alias_value = plant_data.get('别名', '')
            if alias_value:
                # 显示别名数量
                alias_count = len(alias_value.split('、'))
                print(f"   ✅ 别名: '{alias_value}'")
                print(f"       共找到 {alias_count} 个别名")
            else:
                print(f"   ⚠️  别名: 未找到")

            print(f"\n   濒危等级信息:")
            endangered_value = plant_data.get('濒危等级', '')
            if endangered_value:
                print(f"   ✅ 濒危等级: '{endangered_value}'")
                # 检查格式
                if '(' in endangered_value and ')' in endangered_value:
                    print(f"       格式: 规范 (包含括号)")
                else:
                    print(f"       格式: 不规范")
            else:
                print(f"   ⚠️  濒危等级: 未找到 (页面可能没有该信息)")

            print(f"\n   分布信息检查:")
            distribution = plant_data.get('分布', '')
            if distribution:
                if '模式' in distribution:
                    print(f"   ⚠️  警告：分布字段包含模式产地信息: '{distribution[:80]}...'")
                else:
                    print(f"   ✅ 分布: '{distribution[:80]}...'")

            print(f"\n   其他关键字段:")
            key_fields = ['生境', '生活型', '叶特征', '花特征', '果特征']

            for field in key_fields:
                value = plant_data.get(field, '')
                if value:
                    status = "✅" if self.is_valid_field(value) else "⚠️ "
                    print(f"   {status} {field}: '{value[:80]}'")

            all_fields = [
                '中文名', '学名', '科属', '别名', '濒危等级',
                '生活型', '茎特征', '枝特征', '叶特征', '花特征',
                '果特征', '分布', '生境', '物候',
                '花观赏期', '果观赏期', '叶观赏期'
            ]
            valid_count = sum(1 for field in all_fields if self.is_valid_field(plant_data.get(field, '')))

            print(f"\n📊 字段统计:")
            print(f"   总字段: {len(all_fields)}")
            print(f"   有效字段: {valid_count}")
            print(f"   是否满足条件: {'✅' if valid_count >= 10 else '❌'} ({valid_count}/10)")

        return plant_data


def show_menu():
    """显示主菜单"""
    print("\n" + "=" * 60)
    print("🌿 植物数据爬虫 - 精确提取版 (带登录功能)")
    print("=" * 60)
    print("请选择模式:")
    print("1. 🚀 测试单字母页面 (解析前10个物种)")
    print("2. 📋 测试单个物种 (默认: Abelia macrotera)")
    print("3. 🔍 测试箭叶秋葵 (Abelmoschus sagittifolius)")
    print("4. 🎯 批量爬取 (1000条数据，每200条保存一个批次)")
    print("5. 🆕 从上次断点继续爬取")
    print("6. 🔧 手动设置断点")
    print("7. 🔄 从断点继续向后自定义爬取")
    print("8. 🔗 手动合并批次文件到主文件")
    print("9. 🔑 手动登录账号")
    print("0. 🚪 退出程序")


def main():
    """主函数"""
    # 初始化爬虫
    existing_file = "plant_data_final.csv"

    print(f"📂 检测到已有数据文件: {existing_file}" if os.path.exists(
        existing_file) else f"📂 未找到已有数据文件: {existing_file}")

    # 询问是否使用已有数据进行去重
    if os.path.exists(existing_file):
        use_existing = input("是否使用该文件进行去重? (y/n, 默认y): ").strip().lower()
        if use_existing != 'n':
            crawler = PlantCrawlerFinalFixed(existing_file)
        else:
            crawler = PlantCrawlerFinalFixed()
    else:
        crawler = PlantCrawlerFinalFixed()

    try:
        while True:
            show_menu()

            choice = input("\n请输入选择 (0-9): ").strip()

            if choice == "0":
                print("\n👋 感谢使用，再见！")
                break

            elif choice == "1":
                letter = input("请输入要测试的字母 (默认: A): ").strip().upper()
                if not letter or letter not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
                    letter = 'A'

                limit = input("请输入要解析的物种数量 (默认: 10): ").strip()
                limit = int(limit) if limit.isdigit() else 10

                print(f"\n测试字母 {letter} 页面")
                print(f"解析前 {limit} 个物种")
                if crawler.existing_plants:
                    print(f"将跳过 {len(crawler.existing_plants)} 条已有数据")
                print(f"{'=' * 60}")

                species_links = crawler.get_species_links_from_letter(letter)
                if species_links:
                    species_links = species_links[:limit]
                    all_data = []

                    for idx, species_info in enumerate(species_links):
                        print(f"\n{'=' * 40}")
                        print(f"{idx + 1}. 解析物种: {species_info['scientific_name']}")
                        print(f"   链接: {species_info['url']}")
                        print(f"{'=' * 40}")

                        success, final_url = crawler.safe_get(species_info['url'])
                        if not success:
                            print("   ❌ 物种页面访问失败")
                            continue

                        # 🎯 修复：测试模式下跳过重复检查
                        plant_data = crawler.extract_species_info(species_info['scientific_name'],
                                                                  skip_duplicate_check=True)

                        if plant_data and plant_data.get('状态') == '成功':
                            clean_data = {k: v for k, v in plant_data.items() if k != '状态'}
                            all_data.append(clean_data)

                        if idx < len(species_links) - 1:
                            time.sleep(random.uniform(3, 5))

                    if all_data:
                        filename = f"test_letter_{letter}_exact_extraction.csv"
                        crawler.save_batch_data(all_data, filename, 1)

                input("\n👆 按Enter键返回主菜单...")

            elif choice == "2":
                species = input("请输入物种学名 (默认: Abelia macrotera): ").strip()
                if not species:
                    species = "Abelia macrotera"

                crawler.test_single_species(species)
                input("\n👆 按Enter键返回主菜单...")

            elif choice == "3":
                # 专门测试箭叶秋葵
                species = "Abelmoschus sagittifolius"
                print(f"\n🔍 专门测试箭叶秋葵")
                print(f"学名: {species}")
                print(f"{'=' * 60}")

                crawler.test_single_species(species)
                input("\n👆 按Enter键返回主菜单...")

            elif choice == "4" or choice == "5":
                if choice == "5":
                    # 从断点继续模式
                    print(f"\n🔄 从上次断点继续爬取")
                    print(f"{'=' * 60}")

                    if not os.path.exists("crawler_checkpoint.json"):
                        print("❌ 未找到检查点文件，无法从断点继续")
                        print("   将从头开始批量爬取")
                        choice = "4"  # 切换到普通批量爬取模式
                    else:
                        resume = True
                else:
                    print(f"\n🎯 批量爬取模式")
                    print(f"{'=' * 60}")
                    resume = False

                if choice == "4":
                    target_count = input("请输入要爬取的数据条数 (默认: 1000): ").strip()
                    target_count = int(target_count) if target_count.isdigit() else 1000

                    batch_size = input("请输入批次大小 (默认: 200): ").strip()
                    batch_size = int(batch_size) if batch_size.isdigit() else 200

                    confirm = input(
                        f"\n确认开始爬取 {target_count} 条数据，每 {batch_size} 条保存一个批次? (y/n, 默认y): ").strip().lower()

                    if confirm != 'n':
                        print(f"\n开始批量爬取...")
                        print(f"目标: {target_count} 条有效数据")
                        print(f"批次: 每 {batch_size} 条保存一次")
                        print(f"{'=' * 60}")

                        result = crawler.crawl_batch(target_count=target_count, batch_size=batch_size,
                                                     resume_from_checkpoint=resume)

                        if result:
                            print(f"\n✅ 批量爬取完成!")
                            print(f"共收集 {len(result)} 条有效数据")
                        else:
                            print(f"\n❌ 批量爬取失败或未收集到数据")
                    else:
                        print("操作已取消")
                else:
                    # 从断点继续
                    result = crawler.crawl_batch(resume_from_checkpoint=True)

                    if result:
                        print(f"\n✅ 断点继续爬取完成!")
                        print(f"共收集 {len(result)} 条有效数据")
                    else:
                        print(f"\n❌ 断点继续爬取失败或未收集到数据")

                input("\n👆 按Enter键返回主菜单...")

            elif choice == "6":
                print(f"\n🔧 手动设置断点")
                print(f"{'=' * 60}")

                # 显示当前检查点信息（如果有）
                if os.path.exists("crawler_checkpoint.json"):
                    with open("crawler_checkpoint.json", 'r', encoding='utf-8') as f:
                        checkpoint = json.load(f)
                    print(f"当前检查点: {checkpoint.get('last_processed_species', '无')}")
                    print(f"已收集: {checkpoint.get('collected_count', 0)} 条数据")
                    print(f"已处理: {checkpoint.get('processed_species', 0)} 个物种")

                print("\n请输入要设置的断点信息:")
                species_name = input("物种学名 (如: Aconitum ningwuense): ").strip()
                if not species_name:
                    print("❌ 物种学名不能为空")
                    input("\n👆 按Enter键返回主菜单...")
                    continue

                collected_count = input("已收集的数据条数 (默认: 0): ").strip()
                collected_count = int(collected_count) if collected_count.isdigit() else 0

                processed_species = input("已处理的物种数量 (默认: 446): ").strip()
                processed_species = int(processed_species) if processed_species.isdigit() else 446

                print(f"\n📋 断点设置信息:")
                print(f"   物种学名: {species_name}")
                print(f"   已收集数据: {collected_count} 条")
                print(f"   已处理物种: {processed_species} 个")

                confirm = input("\n确认设置断点? (y/n, 默认y): ").strip().lower()
                if confirm != 'n':
                    success = crawler.set_manual_checkpoint(species_name, collected_count, processed_species)
                    if success:
                        print("\n✅ 断点设置成功!")
                        print("   下次可以选择选项5从断点继续爬取")
                    else:
                        print("\n❌ 断点设置失败")
                else:
                    print("操作已取消")

                input("\n👆 按Enter键返回主菜单...")

            elif choice == "7":  # 新增功能
                print(f"\n🔄 从断点继续向后自定义爬取")
                print(f"{'=' * 60}")

                if not os.path.exists("crawler_checkpoint.json"):
                    print("❌ 未找到检查点文件，无法从断点继续")
                    print("   请先设置断点或进行爬取")
                    input("\n👆 按Enter键返回主菜单...")
                    continue

                # 自定义爬取功能
                print(f"📋 当前断点信息:")
                current_collected = crawler.checkpoint_data.get('collected_count', 0)
                last_species = crawler.checkpoint_data.get('last_processed_species', '无')
                print(f"   当前已收集: {current_collected} 条")
                print(f"   上次处理物种: {last_species}")

                try:
                    custom_count = int(input(f"请输入要爬取的数据量 (默认: 100): ").strip() or 100)
                    batch_size = int(input(f"请输入批次大小 (默认: 50): ").strip() or 50)
                except ValueError:
                    print("❌ 输入无效，使用默认值")
                    custom_count = 100
                    batch_size = 50

                # 计算目标总数
                target_count = current_collected + custom_count

                print(f"\n🎯 将从断点开始，继续爬取 {custom_count} 条数据")
                print(f"   当前已收集: {current_collected} 条")
                print(f"   目标总数: {target_count} 条")
                print(f"   批次大小: {batch_size} 条/批次")
                print(f"{'=' * 60}")

                # 设置起始物种
                start_species = crawler.checkpoint_data.get('last_processed_species', '')
                if not start_species:
                    print("❌ 检查点中没有物种信息，无法继续")
                    input("\n👆 按Enter键返回主菜单...")
                    continue

                # 先更新检查点中的collected_count
                crawler.checkpoint_data['collected_count'] = current_collected
                crawler.save_checkpoint(crawler.checkpoint_data)

                # 调用批量爬取函数
                result = crawler.crawl_batch(
                    target_count=target_count,
                    batch_size=batch_size,
                    resume_from_checkpoint=False,
                    start_species=start_species
                )

                if result:
                    print(f"\n✅ 自定义爬取完成!")
                    print(f"共收集 {len(result)} 条有效数据")
                else:
                    print(f"\n❌ 自定义爬取失败或未收集到数据")

                input("\n👆 按Enter键返回主菜单...")

            elif choice == "8":  # 新增合并功能
                print(f"\n🔗 手动合并批次文件到主文件")
                print(f"{'=' * 60}")

                # 检查主文件
                main_file = "plant_data_final.csv"
                if not os.path.exists(main_file):
                    print(f"❌ 主文件 {main_file} 不存在")
                    print("   请先创建主文件或检查文件路径")
                    input("\n👆 按Enter键返回主菜单...")
                    continue

                # 查找所有批次文件
                import glob
                batch_files = sorted(glob.glob("next_plant_data_batch_*.csv"))

                if not batch_files:
                    print("❌ 未找到批次文件 (next_plant_data_batch_*.csv)")
                    print("   请确保批次文件在当前目录下")
                    input("\n👆 按Enter键返回主菜单...")
                    continue

                print(f"📂 找到 {len(batch_files)} 个批次文件:")
                for i, batch_file in enumerate(batch_files, 1):
                    size = os.path.getsize(batch_file) / 1024
                    print(f"   {i:2d}. {batch_file} ({size:.1f} KB)")

                print(f"\n主文件: {main_file}")

                # 检查主文件大小
                if os.path.exists(main_file):
                    main_size = os.path.getsize(main_file) / 1024
                    print(f"主文件大小: {main_size:.1f} KB")

                # 确认合并
                confirm = input("\n确认合并所有批次文件到主文件? (y/n, 默认y): ").strip().lower()
                if confirm != 'n':
                    # 执行合并
                    success = crawler.merge_batch_files(batch_files, main_file)

                    if success:
                        print("\n✅ 合并成功完成!")

                        # 检查最终文件大小
                        if os.path.exists(main_file):
                            final_size = os.path.getsize(main_file) / 1024
                            print(f"最终文件大小: {final_size:.1f} KB")

                            # 读取行数
                            try:
                                with open(main_file, 'r', encoding='utf-8-sig') as f:
                                    reader = csv.reader(f)
                                    row_count = sum(1 for row in reader) - 1  # 减1去除标题行
                                print(f"总数据条数: {row_count} 条")
                            except:
                                print("无法统计总数据条数")
                    else:
                        print("\n❌ 合并失败")
                else:
                    print("操作已取消")

                input("\n👆 按Enter键返回主菜单...")

            elif choice == "9":  # 手动登录
                print(f"\n🔑 手动登录账号")
                print(f"{'=' * 60}")

                success = crawler.manual_login()
                if success:
                    print("✅ 手动登录成功！")
                else:
                    print("❌ 手动登录失败")

                input("\n👆 按Enter键返回主菜单...")

            else:
                print("❌ 无效选择")
                input("\n👆 按Enter键返回主菜单...")

    except KeyboardInterrupt:
        print("\n⚠️  用户中断程序")
        # 保存当前进度到检查点
        if 'crawler' in locals() and crawler.driver:
            print("💾 正在保存检查点...")
            time.sleep(1)
        print("程序已中断")
    except Exception as e:
        print(f"\n❌ 程序出错: {e}")
        import traceback
        traceback.print_exc()
        input("\n👆 按Enter键退出...")
    finally:
        if 'crawler' in locals() and crawler.driver:
            crawler.driver.quit()
            print("\n🔚 浏览器已关闭")

    print("\n👋 程序已退出")


if __name__ == "__main__":
    main()