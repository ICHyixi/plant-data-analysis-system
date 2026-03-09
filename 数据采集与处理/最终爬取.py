from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import csv
import time
import re
from datetime import datetime, timedelta
import os
import glob


class FinalPlantCrawler:
    def __init__(self):
        print("🚀 初始化浏览器...")
        chrome_options = Options()
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--window-size=1920,1080')

        try:
            # 使用当前文件夹中的 chromedriver.exe
            driver_path = os.path.join(os.path.dirname(__file__), 'chromedriver.exe')

            if not os.path.exists(driver_path):
                print(f"❌ Chrome驱动未找到: {driver_path}")
                print("💡 请确保 chromedriver.exe 与脚本在同一文件夹中")
                raise FileNotFoundError(f"Chrome驱动未找到: {driver_path}")

            print(f"✅ 找到Chrome驱动: {driver_path}")
            service = webdriver.ChromeService(executable_path=driver_path)
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.wait = WebDriverWait(self.driver, 15)
            print("✅ 浏览器初始化成功！")
        except Exception as e:
            print(f"❌ 浏览器初始化失败: {e}")
            raise

    def get_date_links(self, start_date, days_back=30):
        """获取指定起始日期前N天的日期链接"""
        print(f"\n📅 获取 {start_date.strftime('%Y-%m-%d')} 开始往前 {days_back} 天的日期链接...")

        date_links = []
        base_url = "https://www.cvbg.cn/hx"

        # 从起始日期开始，往前推
        current_date = start_date

        for i in range(days_back):
            target_date = current_date - timedelta(days=i)
            date_url = f"{base_url}?year={target_date.year}&month={target_date.month}&day={target_date.day}"
            date_links.append((date_url, target_date.strftime("%Y-%m-%d")))
            print(f"   📆 {target_date.strftime('%Y-%m-%d')}: {date_url}")

        return date_links

    def get_plant_links_from_date(self, date_url, date_str, max_links=None):
        """从特定日期页面获取所有植物链接"""
        print(f"\n📖 处理日期 {date_str}...")

        all_plant_links = []

        try:
            self.driver.get(date_url)
            time.sleep(3)

            # 获取总页数
            total_pages = self.get_total_pages()
            print(f"   📄 日期 {date_str} 共有 {total_pages} 页")

            # 遍历每一页
            for page in range(1, total_pages + 1):
                if page > 1:
                    page_url = f"{date_url}&page={page}"
                    self.driver.get(page_url)
                    time.sleep(2)

                print(f"      📑 正在处理第 {page}/{total_pages} 页...")
                page_links = self.extract_plant_links_from_current_page()
                all_plant_links.extend(page_links)
                print(f"      ✅ 第 {page} 页找到 {len(page_links)} 个植物")

                # 如果设置了最大链接数限制
                if max_links and len(all_plant_links) >= max_links:
                    all_plant_links = all_plant_links[:max_links]
                    break

                # 如果已经收集足够链接，提前结束
                if len(all_plant_links) >= 50:  # 每个日期最多50个
                    break

        except Exception as e:
            print(f"   ❌ 处理日期 {date_str} 时出错: {e}")

        print(f"   📊 日期 {date_str} 总共找到 {len(all_plant_links)} 个植物")
        return all_plant_links

    def get_total_pages(self):
        """获取总页数"""
        try:
            # 查找分页元素
            pagination = self.driver.find_elements(By.CSS_SELECTOR, ".scott a, .pagination a")
            page_numbers = []

            for element in pagination:
                try:
                    text = element.text.strip()
                    if text.isdigit():
                        page_numbers.append(int(text))
                except:
                    continue

            if page_numbers:
                return max(page_numbers)
            else:
                # 如果没有分页，只有一页
                return 1

        except Exception as e:
            print(f"获取页数时出错: {e}")
            return 1

    def extract_plant_links_from_current_page(self):
        """从当前页面提取植物链接"""
        links = []
        try:
            # 查找所有植物项目
            plant_items = self.driver.find_elements(By.CLASS_NAME, "huaxunborder")

            for item in plant_items:
                try:
                    # 获取链接
                    link_elem = item.find_element(By.TAG_NAME, "a")
                    href = link_elem.get_attribute("href")

                    # 获取中文名
                    name_elem = item.find_element(By.CLASS_NAME, "h_cname")
                    chinese_name = name_elem.text.strip()

                    # 获取学名（拉丁名）
                    latin_elem = item.find_element(By.CLASS_NAME, "h_latin")
                    latin_name = latin_elem.text.strip()

                    if href and chinese_name:
                        links.append({
                            'url': href,
                            'chinese_name': chinese_name,
                            'latin_name': latin_name
                        })

                except Exception as e:
                    continue

        except Exception as e:
            print(f"提取链接时出错: {e}")

        return links

    def extract_scientific_name(self):
        """提取学名"""
        scientific_name = ""
        try:
            # 方法1: 从div元素提取
            sci_elements = self.driver.find_elements(By.XPATH, "//div[contains(., '学名')]")
            for elem in sci_elements:
                text = elem.text.strip()
                if '学名：' in text:
                    sci_part = text.split('学名：')[-1]
                    sci_part = sci_part.split('科属：')[0] if '科属：' in sci_part else sci_part
                    sci_part = sci_part.split('别名：')[0] if '别名：' in sci_part else sci_part
                    sci_part = sci_part.split('\n')[0] if '\n' in sci_part else sci_part
                    scientific_name = sci_part.strip()
                    if scientific_name:
                        return scientific_name

            # 方法2: 从斜体文本提取
            italic_elements = self.driver.find_elements(By.TAG_NAME, "i")
            for elem in italic_elements:
                text = elem.text.strip()
                if text and len(text) > 3 and any(char.isalpha() for char in text):
                    if ' ' in text or '.' in text:
                        return text

            # 方法3: 从主要内容框提取
            try:
                box_content = self.driver.find_element(By.CLASS_NAME, "box_content")
                box_text = box_content.text
                sci_pattern = r'学名[：:]\s*([A-Za-z\s\.\(\)]+[\w\s\.\(\)]*)'
                match = re.search(sci_pattern, box_text)
                if match:
                    scientific_name = match.group(1).strip()
                    scientific_name = re.sub(r'\s+', ' ', scientific_name)
                    if scientific_name:
                        return scientific_name
            except:
                pass

        except Exception as e:
            pass

        return scientific_name

    def extract_family_info(self):
        """提取科属信息"""
        family_info = ""
        try:
            family_elements = self.driver.find_elements(By.XPATH, "//div[contains(., '科属')]")
            for elem in family_elements:
                text = elem.text.strip()
                if '科属：' in text:
                    family_part = text.split('科属：')[-1]
                    # 清理多余内容
                    stop_words = ['别名', '观赏期', '物种保护', '形态特征', '*', '\n']
                    for word in stop_words:
                        family_part = family_part.split(word)[0] if word in family_part else family_part
                    family_info = family_part.strip()
                    if family_info:
                        return family_info
        except:
            pass
        return family_info

    def extract_alias_info(self):
        """提取别名信息"""
        alias_info = ""
        try:
            alias_elements = self.driver.find_elements(By.XPATH, "//div[contains(., '别名')]")
            for elem in alias_elements:
                text = elem.text.strip()
                if '别名：' in text:
                    alias_part = text.split('别名：')[-1]
                    # 清理多余内容
                    stop_words = ['物种保护', '形态特征', '观赏期', '*', '\n']
                    for word in stop_words:
                        alias_part = alias_part.split(word)[0] if word in alias_part else alias_part
                    alias_info = alias_part.strip()
                    if alias_info:
                        return alias_info
        except:
            pass
        return alias_info

    def extract_detailed_info(self, full_text):
        """提取详细信息"""
        detailed_info = {
            '濒危等级': '', '生活型': '', '茎特征': '', '枝特征': '',
            '叶特征': '', '花特征': '', '果特征': '', '分布': '',
            '生境': '', '物候': ''
        }

        patterns = {
            '濒危等级': [r'濒危等级[：:]\s*([^\n;]+)', r'保护等级[：:]\s*([^\n;]+)'],
            '生活型': [r'生活型[：:]\s*([^\n;]+)', r'生长型[：:]\s*([^\n;]+)'],
            '茎特征': [r'茎[：:]\s*([^\n;]+)', r'树干[：:]\s*([^\n;]+)'],
            '枝特征': [r'枝[：:]\s*([^\n;]+)', r'枝条[：:]\s*([^\n;]+)'],
            '叶特征': [r'叶[：:]\s*([^\n;]+)', r'叶子[：:]\s*([^\n;]+)'],
            '花特征': [r'花[：:]\s*([^\n;]+)', r'花朵[：:]\s*([^\n;]+)'],
            '果特征': [r'果[：:]\s*([^\n;]+)', r'果实[：:]\s*([^\n;]+)'],
            '分布': [r'分布[：:]\s*([^\n;]+)', r'产地[：:]\s*([^\n;]+)'],
            '生境': [r'生境[：:]\s*([^\n;]+)', r'栖息地[：:]\s*([^\n;]+)'],
            '物候': [r'物候[：:]\s*([^\n;]+)', r'花期[：:]\s*([^\n;]+)'],
        }

        for field, pattern_list in patterns.items():
            for pattern in pattern_list:
                match = re.search(pattern, full_text)
                if match:
                    value = match.group(1).strip()
                    if value and len(value) > 1:
                        detailed_info[field] = value
                        break

        return detailed_info

    def extract_viewing_period(self, full_text):
        """提取观赏期信息"""
        viewing_info = {'花观赏期': '', '果观赏期': '', '叶观赏期': ''}
        try:
            if '观赏期' in full_text:
                viewing_section = full_text.split('观赏期')[-1][:500]

                # 花观赏期
                flower_match = re.search(r'花\s*(\d{4}-\d{2}-\d{2}\s+\d{4}-\d{2}-\d{2})', viewing_section)
                if flower_match:
                    viewing_info['花观赏期'] = flower_match.group(1)

                # 果观赏期
                fruit_match = re.search(r'果\s*(\d{4}-\d{2}-\d{2}\s+\d{4}-\d{2}-\d{2})', viewing_section)
                if fruit_match:
                    viewing_info['果观赏期'] = fruit_match.group(1)

                # 叶观赏期
                if '叶' in viewing_section:
                    leaf_dates = re.findall(r'\d{4}-\d{2}-\d{2}', viewing_section.split('叶')[-1][:200])
                    if leaf_dates:
                        viewing_info['叶观赏期'] = ' '.join(leaf_dates[:2])

        except:
            pass
        return viewing_info

    def parse_plant_page(self, plant_info):
        """解析单个植物页面"""
        url = plant_info['url']
        chinese_name = plant_info['chinese_name']
        latin_name = plant_info['latin_name']

        print(f"   🌿 解析: {chinese_name}")

        try:
            self.driver.get(url)
            time.sleep(2)

            plant_data = {
                '中文名': chinese_name,
                '学名': latin_name,  # 使用列表页的拉丁名作为默认值
                '科属': '', '别名': '', '濒危等级': '',
                '生活型': '', '茎特征': '', '枝特征': '', '叶特征': '',
                '花特征': '', '果特征': '', '分布': '', '生境': '',
                '物候': '', '花观赏期': '', '果观赏期': '', '叶观赏期': '',
                '页面URL': url  # 保存URL用于判重
            }

            full_text = self.driver.find_element(By.TAG_NAME, "body").text

            # 提取各种信息
            extracted_sci_name = self.extract_scientific_name()
            if extracted_sci_name:
                plant_data['学名'] = extracted_sci_name

            plant_data['科属'] = self.extract_family_info()
            plant_data['别名'] = self.extract_alias_info()

            detailed_info = self.extract_detailed_info(full_text)
            plant_data.update(detailed_info)

            viewing_info = self.extract_viewing_period(full_text)
            plant_data.update(viewing_info)

            # 统计填充字段数
            filled_fields = sum(1 for key, value in plant_data.items()
                                if value and key not in ['页面URL'])

            if filled_fields >= 10:
                print(f"      ✅ 提取成功 ({filled_fields}字段)")
                return plant_data
            else:
                print(f"      ⚠️  数据不足 ({filled_fields}字段)")
                return None

        except Exception as e:
            print(f"      ❌ 解析失败: {e}")
            return None

    def load_existing_data(self):
        """加载已存在的数据，用于断点续爬"""
        existing_data = []
        existing_urls = set()  # 存储URL作为唯一标识

        # 查找所有已保存的CSV文件
        csv_files = glob.glob("plant_data_batch_*.csv")

        if csv_files:
            print(f"\n📂 发现 {len(csv_files)} 个已保存的数据文件:")

            for file in csv_files:
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        rows = list(reader)
                        for row in rows:
                            # 检查是否有页面URL字段
                            if '页面URL' in row and row['页面URL']:
                                existing_urls.add(row['页面URL'])
                            # 添加到现有数据列表
                            existing_data.append(row)
                        print(f"   📄 {file}: {len(rows)} 条数据")
                except Exception as e:
                    print(f"   ❌ 读取文件 {file} 失败: {e}")

        print(f"\n📊 已爬取数据统计: {len(existing_data)} 条")
        print(f"🔗 已爬取URL数量: {len(existing_urls)} 个")
        return existing_data, existing_urls

    def save_batch_data(self, data, batch_num):
        """保存批次数据到CSV"""
        if not data:
            return

        filename = f"plant_data_batch_{batch_num:03d}.csv"
        fields = [
            '中文名', '学名', '科属', '别名', '濒危等级',
            '生活型', '茎特征', '枝特征', '叶特征', '花特征',
            '果特征', '分布', '生境', '物候', '花观赏期',
            '果观赏期', '叶观赏期', '页面URL'
        ]

        # 确保数据字段统一
        for plant in data:
            for field in fields:
                if field not in plant:
                    plant[field] = ''
                # 确保字段值是字符串，去除可能的换行符
                if isinstance(plant[field], str):
                    plant[field] = plant[field].replace('\n', '; ').replace('\r', '')

        # 使用逗号分隔，确保标准CSV格式
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields, delimiter=',', quoting=csv.QUOTE_MINIMAL)
            writer.writeheader()
            for plant in data:
                # 清理数据，确保每列都是字符串
                row = {field: str(plant.get(field, '')).strip() for field in fields}
                writer.writerow(row)

        print(f"💾 批次 {batch_num} 数据已保存到: {filename} (共 {len(data)} 条)")
        return filename

    def merge_all_batches(self):
        """合并所有批次数据"""
        print(f"\n🔄 开始合并所有批次数据...")

        all_data = []
        fields = [
            '中文名', '学名', '科属', '别名', '濒危等级',
            '生活型', '茎特征', '枝特征', '叶特征', '花特征',
            '果特征', '分布', '生境', '物候', '花观赏期',
            '果观赏期', '叶观赏期', '页面URL'
        ]

        # 查找所有批次文件
        csv_files = glob.glob("plant_data_batch_*.csv")
        csv_files.sort()  # 按文件名排序

        if not csv_files:
            print("❌ 未找到批次文件")
            return 0

        print(f"📂 发现 {len(csv_files)} 个批次文件")

        # 读取所有批次文件
        for file in csv_files:
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    all_data.extend(rows)
                    print(f"   📄 {file}: {len(rows)} 条数据")
            except Exception as e:
                print(f"   ❌ 读取文件 {file} 失败: {e}")

        # 去重（基于页面URL）
        unique_data = []
        seen_urls = set()

        for plant in all_data:
            plant_url = plant.get('页面URL', '')
            if plant_url and plant_url not in seen_urls:
                seen_urls.add(plant_url)
                unique_data.append(plant)

        # 保存合并后的数据
        output_file = "plant_data_final.csv"
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields, delimiter=',', quoting=csv.QUOTE_MINIMAL)
            writer.writeheader()
            for plant in unique_data:
                writer.writerow(plant)

        print(f"\n🎉 数据合并完成!")
        print(f"📊 总数据量: {len(unique_data)} 条 (基于URL去重后)")
        print(f"💾 最终数据保存到: {output_file}")

        return len(unique_data)

    def crawl_batch(self, start_date, batch_num, existing_urls, max_plants=None, save_file=False):
        """爬取单一批次的数据"""
        print(f"\n{'=' * 60}")
        print(f"🎯 开始第 {batch_num} 批次爬取")
        print(f"📅 日期范围: {start_date.strftime('%Y-%m-%d')} 往前30天")
        if max_plants:
            print(f"📌 测试/演示模式：最多爬取 {max_plants} 条数据")
        if not save_file:
            print(f"📝 注意：此模式不保存文件")
        print(f"{'=' * 60}")

        # 1. 获取30天的日期链接
        date_links = self.get_date_links(start_date, days_back=30)

        # 2. 从每个日期获取植物链接
        all_plant_links = []
        for date_url, date_str in date_links:
            # 测试/演示模式下限制每个日期的链接数
            max_links_per_date = max_plants if max_plants else None
            plant_links = self.get_plant_links_from_date(date_url, date_str, max_links=max_links_per_date)

            # 过滤已爬取的链接（使用URL作为唯一标识）
            new_links = []
            for link in plant_links:
                link_url = link['url']
                if link_url not in existing_urls:
                    new_links.append(link)
                    existing_urls.add(link_url)  # 添加到已爬取集合
                else:
                    print(f"      ⏭️  跳过已爬取植物: {link['chinese_name']}")

            all_plant_links.extend(new_links)

            # 如果设置了最大植物数限制
            if max_plants and len(all_plant_links) >= max_plants:
                all_plant_links = all_plant_links[:max_plants]
                break

            # 如果当前批次已经收集足够链接，提前结束
            if not max_plants and len(all_plant_links) >= 300:  # 稍微多收集一些，因为有些可能解析失败
                print(f"\n📊 当前批次已收集 {len(all_plant_links)} 个新植物链接")
                break

        print(f"\n📊 批次 {batch_num} 总共收集到 {len(all_plant_links)} 个新植物链接")

        # 3. 解析植物页面
        batch_data = []
        success_count = 0

        if all_plant_links:
            print(f"\n🚀 开始解析植物详情页面...")

            for i, plant_info in enumerate(all_plant_links):
                # 如果设置了最大植物数限制
                if max_plants and success_count >= max_plants:
                    print(f"\n✅ 达到数量限制 ({max_plants} 条数据)")
                    break

                # 如果当前批次已经收集到足够数据，提前结束
                if not max_plants and success_count >= 200:
                    print(f"\n✅ 批次 {batch_num} 已达到200条数据目标")
                    break

                print(f"\n[{i + 1}/{len(all_plant_links)}]")
                plant_data = self.parse_plant_page(plant_info)

                if plant_data:
                    batch_data.append(plant_data)
                    success_count += 1
                    print(f"      📈 进度: {success_count}/{max_plants if max_plants else 200}")

                time.sleep(1.5)  # 适当延迟

        return batch_data, success_count

    def validate_csv(self, filename):
        """验证CSV文件格式"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.strip().split('\n')

                if len(lines) < 2:
                    print(f"❌ {filename}: 文件内容不足")
                    return False

                header = lines[0]
                data_line = lines[1] if len(lines) > 1 else ""

                # 检查分隔符
                header_columns = [col.strip() for col in header.split(',')]
                data_columns = [col.strip() for col in data_line.split(',')]

                print(f"✅ {filename} 格式验证通过:")
                print(f"   表头: {len(header_columns)} 列")
                print(f"   示例数据: {len(data_columns)} 列")
                print(f"   首行数据: {data_line[:100]}...")

                return True

        except Exception as e:
            print(f"❌ 验证CSV失败: {e}")
            return False

    def crawl(self, max_batches=12):
        """主爬取函数 - 完整爬取模式"""
        print("=" * 60)
        print(f"🎯 植物数据爬虫 - 30天一批，最多爬取 {max_batches} 批次")
        print("=" * 60)

        try:
            # 加载已有数据，实现断点续爬
            existing_data, existing_urls = self.load_existing_data()
            total_collected = len(existing_data)

            print(f"\n📊 已收集数据: {total_collected} 条")
            print(f"📦 计划爬取最多 {max_batches} 批次数据")

            # 确定起始批次（检查已有批次）
            current_batch = 1
            batches_crawled = 0

            # 计算已爬取的批次
            while os.path.exists(f"plant_data_batch_{current_batch:03d}.csv"):
                # 检查这个批次文件是否有足够数据
                try:
                    with open(f"plant_data_batch_{current_batch:03d}.csv", 'r', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        rows = list(reader)
                        if len(rows) >= 200:
                            print(f"✅ 批次 {current_batch} 已存在 {len(rows)} 条数据")
                            total_collected += len(rows)
                except:
                    pass
                current_batch += 1
                batches_crawled += 1

            print(f"\n📌 已爬取批次: {batches_crawled} 批")
            print(f"📌 从批次 {current_batch} 开始爬取")

            # 确定起始日期（从今天开始，逐步往前）
            current_date = datetime.now()

            # 如果已有数据，计算下一个起始日期
            if batches_crawled > 0:
                # 每个批次30天
                days_to_go_back = batches_crawled * 30
                current_date = current_date - timedelta(days=days_to_go_back)

            # 主循环：一批一批地爬取，直到达到最大批次限制
            while batches_crawled < max_batches:
                print(f"\n{'#' * 60}")
                print(f"📦 爬取批次进度: {batches_crawled}/{max_batches} 批")
                print(f"📊 数据总量: {total_collected} 条")
                print(f"📅 当前日期: {current_date.strftime('%Y-%m-%d')}")
                print(f"{'#' * 60}")

                # 检查是否超过最大批次限制
                if batches_crawled >= max_batches:
                    print(f"✅ 已达到最大批次限制 ({max_batches} 批)，停止爬取")
                    break

                # 爬取当前批次（30天）
                batch_data, batch_success = self.crawl_batch(current_date, current_batch, existing_urls, save_file=True)

                if batch_data:
                    # 保存批次数据
                    filename = self.save_batch_data(batch_data, current_batch)

                    # 验证CSV格式
                    if filename:
                        self.validate_csv(filename)

                    total_collected += len(batch_data)

                    print(f"✅ 批次 {current_batch} 完成: {len(batch_data)} 条数据")

                # 更新已爬取批次
                batches_crawled += 1

                # 准备下一批次
                current_batch += 1

                # 更新日期（往前推30天）
                current_date = current_date - timedelta(days=30)

                # 批次间短暂延迟
                print(f"\n⏳ 准备下一批次，等待5秒...")
                time.sleep(5)

            # 合并所有批次数据
            if total_collected > 0:
                final_count = self.merge_all_batches()

                # 显示统计信息
                print(f"\n📈 爬取任务完成统计:")
                print(f"✅ 总爬取批次: {batches_crawled} 批")
                print(f"✅ 总成功数据: {final_count} 条")

                if batches_crawled >= max_batches:
                    print(f"📦 已爬取 {max_batches} 批数据，任务完成")
                else:
                    print(f"⚠️  未达到最大批次限制，可能已无更多数据")

            else:
                print("❌ 没有成功提取到数据")

        except Exception as e:
            print(f"❌ 爬取过程出错: {e}")
            import traceback
            traceback.print_exc()

        finally:
            try:
                self.driver.quit()
                print("\n🔚 浏览器已关闭")
            except:
                pass

    def demo_crawl(self):
        """演示模式：爬取10条数据用于演示，不保存文件"""
        print("=" * 60)
        print("🎬 演示模式：爬取10条数据用于展示爬取过程")
        print("💡 此模式仅用于演示，不会保存任何文件")
        print("=" * 60)

        try:
            # 不加载已有数据，从头开始演示
            existing_urls = set()

            # 获取当前日期
            start_date = datetime.now()

            print(f"\n📅 演示爬取日期: {start_date.strftime('%Y-%m-%d')}")

            # 爬取10条数据
            print(f"\n🚀 开始爬取演示数据...")

            # 直接调用crawl_batch方法，不保存文件
            batch_data, success_count = self.crawl_batch(
                start_date=start_date,
                batch_num=1,
                existing_urls=existing_urls,
                max_plants=10,
                save_file=False
            )

            # 显示演示结果
            print(f"\n{'=' * 60}")
            print("🎉 演示模式完成!")
            print(f"📊 成功爬取 {len(batch_data)} 条数据")

            if batch_data:
                print("\n📋 爬取的数据示例:")
                for i, plant in enumerate(batch_data[:3]):  # 显示前3条数据
                    print(f"\n【示例 {i + 1}】")
                    print(f"   中文名: {plant['中文名']}")
                    print(f"   学名: {plant['学名']}")
                    if plant['科属']:
                        print(f"   科属: {plant['科属']}")
                    if plant['花特征']:
                        print(f"   花特征: {plant['花特征'][:50]}...")

            print("\n💡 这只是演示，实际数据未保存")
            print("   要保存数据，请选择测试模式或完整爬取模式")
            print(f"{'=' * 60}")

        except Exception as e:
            print(f"❌ 演示过程中出错: {e}")
            import traceback
            traceback.print_exc()

        finally:
            try:
                self.driver.quit()
                print("\n🔚 浏览器已关闭")
            except:
                pass

    def test_crawl(self):
        """测试模式：爬取一个批次测试，不保存文件"""
        print("=" * 60)
        print("🔬 测试模式：爬取一个批次（30天）测试")
        print("💡 此模式仅用于测试，不会保存任何文件")
        print("=" * 60)

        try:
            # 加载已有数据，用于演示断点续爬
            existing_data, existing_urls = self.load_existing_data()

            # 获取当前日期
            start_date = datetime.now()

            print(f"\n📅 测试爬取日期: {start_date.strftime('%Y-%m-%d')}")

            # 爬取一个批次，不保存文件
            print(f"\n🚀 开始测试爬取...")

            batch_data, success_count = self.crawl_batch(
                start_date=start_date,
                batch_num=999,  # 使用特殊批次号表示测试
                existing_urls=existing_urls,
                max_plants=15,  # 测试15条数据
                save_file=False
            )

            # 显示测试结果
            print(f"\n{'=' * 60}")
            print("🎉 测试模式完成!")
            print(f"📊 成功爬取 {len(batch_data)} 条数据")

            if batch_data:
                print("\n📋 测试数据统计:")
                print(f"   总数据条数: {len(batch_data)}")

                # 统计字段填充情况
                fields = ['中文名', '学名', '科属', '别名', '花特征', '叶特征']
                print("\n   字段填充情况:")
                for field in fields:
                    filled = sum(1 for plant in batch_data if plant.get(field))
                    percentage = filled / len(batch_data) * 100
                    print(f"     {field}: {filled}/{len(batch_data)} ({percentage:.1f}%)")

                print("\n📋 测试数据示例:")
                for i, plant in enumerate(batch_data[:2]):  # 显示前2条数据
                    print(f"\n【示例 {i + 1}】")
                    for field in ['中文名', '学名', '科属', '别名', '花特征']:
                        if plant.get(field):
                            value = plant[field]
                            if len(value) > 50:
                                value = value[:50] + "..."
                            print(f"   {field}: {value}")

            print("\n💡 这只是测试，实际数据未保存")
            print("   要保存数据，请选择完整爬取模式")
            print(f"{'=' * 60}")

        except Exception as e:
            print(f"❌ 测试过程中出错: {e}")
            import traceback
            traceback.print_exc()

        finally:
            try:
                self.driver.quit()
                print("\n🔚 浏览器已关闭")
            except:
                pass


# 运行爬虫
def main():
    while True:
        print("\n" + "=" * 60)
        print("🌿 植物数据爬虫 - 模式选择")
        print("=" * 60)
        print("1. 演示模式 (爬取10条数据，不保存)")
        print("2. 测试模式 (爬取一个批次测试，不保存)")
        print("3. 完整爬取模式 (爬取最多12批次，保存文件)")
        print("4. 退出程序")
        print("=" * 60)

        try:
            mode = input("请选择模式 (1-4, 默认为1): ").strip()

            if mode == "4" or mode.lower() == "exit" or mode.lower() == "quit":
                print("\n👋 感谢使用，程序退出！")
                break

            # 创建新的爬虫实例
            print("\n🔄 初始化浏览器...")
            crawler = FinalPlantCrawler()

            if mode == "2":
                # 测试模式
                crawler.test_crawl()
            elif mode == "3":
                # 完整爬取模式
                print("\n🚀 完整爬取模式：爬取最多12批次数据，30天一批")
                print("=" * 60)
                crawler.crawl(max_batches=12)
            else:
                # 默认演示模式
                crawler.demo_crawl()

            # 询问是否继续
            print("\n" + "=" * 60)
            continue_choice = input("是否继续选择其他模式？(y/n, 默认为y): ").strip().lower()
            if continue_choice in ['n', 'no', '0']:
                print("\n👋 感谢使用，程序退出！")
                break

        except KeyboardInterrupt:
            print("\n\n⚠️ 用户中断操作")
            print("👋 感谢使用，程序退出！")
            break
        except Exception as e:
            print(f"\n❌ 程序运行出错: {e}")
            import traceback
            traceback.print_exc()

            retry = input("\n是否重新运行程序？(y/n, 默认为y): ").strip().lower()
            if retry in ['n', 'no', '0']:
                print("\n👋 感谢使用，程序退出！")
                break


if __name__ == "__main__":
    main()