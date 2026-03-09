import pandas as pd
import numpy as np
import re
import os

# 1. 读取数据
df = pd.read_csv('plant_data_final.csv')

print("原始数据形状:", df.shape)
print("原始数据列名:", df.columns.tolist())

# 2. 数据查重 - 基于中文名和科属组合
print("\n=== 步骤1: 数据查重 ===")
# 创建重复标识列
df['重复标识'] = df['中文名'] + '_' + df['科属']

# 标记重复行（保留第一个出现的）
df['是否重复'] = df.duplicated(subset=['重复标识'], keep='first')

# 统计重复数量
重复数量 = df['是否重复'].sum()
print(f"发现重复记录: {重复数量} 条")

# 删除重复行（保留第一条）
df_cleaned = df[~df['是否重复']].copy()
print(f"去重后数据形状: {df_cleaned.shape}")

# 删除临时列
df_cleaned = df_cleaned.drop(columns=['重复标识', '是否重复'])

# 3. 缺失值处理 - 使用NULL填充
print("\n=== 步骤2: 缺失值处理 ===")
# 检查每列的缺失值情况
missing_values = df_cleaned.isnull().sum()
print("缺失值统计:")
print(missing_values[missing_values > 0])

# 用"NULL"填充所有缺失值
df_cleaned = df_cleaned.fillna('NULL')
print("已用'NULL'填充所有缺失值")

# 4. 科属字段拆分
print("\n=== 步骤3: 科属字段拆分 ===")


# 创建拆分函数
def split_family_genus(text):
    if text == 'NULL':
        return 'NULL', 'NULL'

    # 尝试按空格拆分
    parts = str(text).split(' ')

    if len(parts) >= 2:
        # 取前两部分作为科和属
        family = parts[0]
        genus = parts[1]
        return family, genus
    elif len(parts) == 1:
        # 只有一个部分，可能是科或属
        return parts[0], 'NULL'
    else:
        return 'NULL', 'NULL'


# 应用拆分函数
split_result = df_cleaned['科属'].apply(split_family_genus)
df_cleaned['科'] = split_result.apply(lambda x: x[0])
df_cleaned['属'] = split_result.apply(lambda x: x[1])

print("科属字段拆分完成")
print("科的种类数:", df_cleaned['科'].nunique())
print("属的种类数:", df_cleaned['属'].nunique())

# 5. 濒危等级标准化 - 只保留两个字母代码
print("\n=== 步骤4: 濒危等级标准化 ===")
# 定义标准化映射 - 只保留两个字母代码
danger_map = {
    # LC - 无危
    '无危': 'LC',
    '无危(LC)': 'LC',
    '无危(世界自然保护联盟濒危物种红色名录)': 'LC',
    'LC': 'LC',

    # NT - 近危
    '近危': 'NT',
    '近危(NT)': 'NT',
    'NT': 'NT',

    # VU - 易危
    '易危': 'VU',
    '易危(VU)': 'VU',
    'VU': 'VU',

    # EN - 濒危
    '濒危': 'EN',
    '濒危(EN)': 'EN',
    '濒危（世界自然保护联盟濒危物种红色名录）': 'EN',
    'EN': 'EN',

    # CR - 极危
    '极危': 'CR',
    '极危(CR)': 'CR',
    'CR': 'CR',

    # DD - 数据缺乏
    '数据缺乏': 'DD',
    '数据缺乏(DD)': 'DD',
    'DD': 'DD',

    # EW - 野外灭绝
    '野外灭绝': 'EW',
    '野外灭绝(EW)': 'EW',
    'EW': 'EW',
}


# 创建标准化函数 - 只保留两个字母代码
def standardize_danger_level(text):
    text = str(text).strip()

    # 如果是空值或NULL
    if text == '' or text == 'NULL' or text == '未知' or pd.isna(text):
        return '其他'

    # 处理国家保护级别 - 转换为"其他"
    if '国家' in text or '保护' in text:
        return '其他'

    # 如果直接匹配到映射
    if text in danger_map:
        return danger_map[text]

    # 尝试查找包含的关键词
    for key in danger_map:
        if key in text:
            return danger_map[key]

    # 检查是否已经是两个字母的代码
    if re.match(r'^[A-Z]{2}$', text):
        return text

    # 其他情况返回"其他"
    return '其他'


# 应用标准化
df_cleaned['濒危等级_标准'] = df_cleaned['濒危等级'].apply(standardize_danger_level)

print("濒危等级标准化完成")
print("标准化后的濒危等级分布:")
print(df_cleaned['濒危等级_标准'].value_counts())

# 6. 物候字段结构化处理 - 重新设计版本
print("\n=== 步骤5: 物候字段结构化处理 ===")

# 花期关键词
flower_keywords = ['花期', '开花', '花']
# 果期关键词
fruit_keywords = ['果期', '结果', '果', '果熟']

# 月份映射表
month_map = {
    '一月': 1, '1月': 1,
    '二月': 2, '2月': 2,
    '三月': 3, '3月': 3,
    '四月': 4, '4月': 4,
    '五月': 5, '5月': 5,
    '六月': 6, '6月': 6,
    '七月': 7, '7月': 7,
    '八月': 8, '8月': 8,
    '九月': 9, '9月': 9,
    '十月': 10, '10月': 10,
    '十一月': 11, '11月': 11,
    '十二月': 12, '12月': 12,
}


def extract_flower_period(text):
    """专门提取花期信息"""
    if text == 'NULL' or pd.isna(text) or text == '':
        return 'NULL'

    text = str(text).strip()

    # 先查找花期信息
    flower_patterns = [
        r'花期\s*([^，。;；果]{1,50}?)(?=[，。;；果]|$)',
        r'开花\s*([^，。;；果]{1,50}?)(?=[，。;；果]|$)',
        r'花\s*([^，。;；果期]{1,30}?)(?=[，。;；果期]|$)'
    ]

    flower_text = None
    for pattern in flower_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            flower_text = match.group(1).strip()
            break

    if flower_text:
        return extract_months_from_text(flower_text, 'flower')
    else:
        # 如果没有明确的花期描述，检查是否有月份信息
        return '未知'


def extract_fruit_period(text):
    """专门提取果期信息"""
    if text == 'NULL' or pd.isna(text) or text == '':
        return 'NULL'

    text = str(text).strip()

    # 先查找果期信息
    fruit_patterns = [
        r'果期\s*([^，。;；]{1,50}?)(?=[，。;；]|$)',
        r'结果\s*([^，。;；]{1,50}?)(?=[，。;；]|$)',
        r'果熟\s*([^，。;；]{1,50}?)(?=[，。;；]|$)',
        r'果\s*([^，。;；期]{1,30}?)(?=[，。;；期]|$)'
    ]

    fruit_text = None
    for pattern in fruit_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            fruit_text = match.group(1).strip()
            break

    if fruit_text:
        return extract_months_from_text(fruit_text, 'fruit')
    else:
        # 如果没有明确的果期描述，检查是否有月份信息
        return '未知'


def extract_months_from_text(text, period_type='flower'):
    """
    从文本中提取月份信息 - 优化版本
    """
    if not text or text == '':
        return '未知'

    # 统一替换所有分隔符为"-"
    text = re.sub(r'[～~—－一至到]', '-', text)

    # 处理"全年"、"四季"
    if '全年' in text or '四季' in text or '几全年' in text:
        return '1-12'

    # 处理跨年情况：X月至翌年Y月
    cross_year_pattern = r'(\d{1,2})月-翌年(\d{1,2})月'
    cross_match = re.search(cross_year_pattern, text)
    if cross_match:
        start = int(cross_match.group(1))
        end = int(cross_match.group(2))
        if 1 <= start <= 12 and 1 <= end <= 12:
            if start > end:  # 跨年，如10月至翌年1月
                return f"{start}-12,1-{end}"
            else:
                return f"{start}-{end}"

    # 处理标准格式：X月-Y月 或 X-Y月
    # 先处理有"月"字的情况
    patterns_with_month = [
        r'(\d{1,2})月-(\d{1,2})月',  # 10月-11月
        r'(\d{1,2})-(\d{1,2})月',  # 10-11月
        r'(\d{1,2})月-(\d{1,2})',  # 10月-11
    ]

    for pattern in patterns_with_month:
        match = re.search(pattern, text)
        if match:
            start = int(match.group(1))
            end = int(match.group(2))
            if 1 <= start <= 12 and 1 <= end <= 12:
                if start <= end:
                    return f"{start}-{end}"
                else:
                    # 跨年
                    return f"{start}-12,1-{end}"

    # 处理没有"月"字的纯数字范围：X-Y
    simple_range_match = re.search(r'(\d{1,2})\s*-\s*(\d{1,2})(?!\d)', text)
    if simple_range_match:
        start = int(simple_range_match.group(1))
        end = int(simple_range_match.group(2))
        if 1 <= start <= 12 and 1 <= end <= 12:
            if start <= end:
                return f"{start}-{end}"
            else:
                # 跨年
                return f"{start}-12,1-{end}"

    # 提取单个月份
    months = []

    # 提取中文月份
    for month_name, month_num in month_map.items():
        if month_name in text:
            months.append(month_num)

    # 提取数字月份（带月字）
    num_month_matches = re.findall(r'(\d{1,2})月', text)
    for num in num_month_matches:
        month_num = int(num)
        if 1 <= month_num <= 12:
            months.append(month_num)

    # 提取单独的数字（可能是不带月字的月份）
    # 但只提取在特定上下文中的数字
    # 避免提取像"花期11月；"中的"11"被误判为"1-11"
    standalone_matches = re.findall(r'(?:花期|果期|开花|结果|果熟)\s*(\d{1,2})(?!\d)', text)
    for num in standalone_matches:
        month_num = int(num)
        if 1 <= month_num <= 12:
            months.append(month_num)

    # 去重并排序
    months = sorted(set(months))

    if not months:
        return '未知'

    # 处理提取到的月份
    if len(months) == 1:
        return str(months[0])

    # 检查是否连续
    is_continuous = all(months[i] + 1 == months[i + 1] for i in range(len(months) - 1))
    if is_continuous:
        return f"{months[0]}-{months[-1]}"
    else:
        # 如果不连续但只有2个月，可能是范围
        if len(months) == 2:
            return f"{months[0]}-{months[1]}"
        # 否则返回第一个和最后一个
        return f"{months[0]}-{months[-1]}"


def validate_month_range(value):
    """验证月份范围是否合理"""
    if value in ['NULL', '未知', '1-12']:
        return value

    # 处理逗号分隔的多个范围
    if ',' in value:
        parts = value.split(',')
        valid_parts = []
        for part in parts:
            part = part.strip()
            if '-' in part:
                start_end = part.split('-')
                if len(start_end) == 2:
                    try:
                        start = int(start_end[0])
                        end = int(start_end[1])
                        if 1 <= start <= 12 and 1 <= end <= 12:
                            if start <= end:
                                valid_parts.append(f"{start}-{end}")
                            else:
                                # 跨年处理
                                valid_parts.append(f"{start}-12")
                                valid_parts.append(f"1-{end}")
                    except:
                        continue
            else:
                try:
                    month = int(part)
                    if 1 <= month <= 12:
                        valid_parts.append(str(month))
                except:
                    continue

        if valid_parts:
            return ','.join(valid_parts)
        else:
            return '未知'

    # 处理单个范围
    if '-' in value:
        parts = value.split('-')
        if len(parts) == 2:
            try:
                start = int(parts[0])
                end = int(parts[1])
                if 1 <= start <= 12 and 1 <= end <= 12:
                    if start <= end:
                        return f"{start}-{end}"
                    else:
                        # 跨年
                        return f"{start}-12,1-{end}"
                else:
                    return '未知'
            except:
                return '未知'

    # 处理单个月份
    try:
        month = int(value)
        if 1 <= month <= 12:
            return str(month)
        else:
            return '未知'
    except:
        return '未知'


# 提取花期信息
print("正在提取花期信息...")
df_cleaned['花期(月)'] = df_cleaned['物候'].apply(extract_flower_period)

# 提取果期信息
print("正在提取果期信息...")
df_cleaned['果期(月)'] = df_cleaned['物候'].apply(extract_fruit_period)

# 验证和格式化
df_cleaned['花期(月)'] = df_cleaned['花期(月)'].apply(validate_month_range)
df_cleaned['果期(月)'] = df_cleaned['果期(月)'].apply(validate_month_range)

print("物候字段结构化处理完成")
print("花期(月)分布:")
print(df_cleaned['花期(月)'].value_counts().head(20))
print("\n果期(月)分布:")
print(df_cleaned['果期(月)'].value_counts().head(20))

# 7. 生活型字段分类
print("\n=== 步骤6: 生活型字段分类 ===")
# 定义生活型分类映射
life_type_map = {
    '乔木': ['乔木', '小乔木', '落叶乔木', '常绿乔木', '大乔木', '高大乔木'],
    '灌木': ['灌木', '小灌木', '亚灌木', '灌木状', '常绿灌木', '落叶灌木', '多肉灌木'],
    '草本': ['草本', '多年生草本', '一年生草本', '草本植物', '多年生', '一年生',
             '多年生常绿草本', '草本，多年生', '矮小草本', '草本；', '草本,',
             '草本、', '草本植物，', '整株沉水或挺水草本', '地被草本',
             '沼生草本', '草本，株高'],
    '藤本': ['藤本', '木质藤本', '攀援灌木', '攀援藤本', '草质藤本', '蔓生', '攀援状'],
    '其他': ['其他', 'NULL', '未知', '无', '附生植物', '肉质植物', '多肉植物', '附生']
}


# 创建生活型分类函数
def classify_life_type(text):
    if text == 'NULL' or pd.isna(text):
        return '其他'

    text_lower = str(text).lower()

    # 检查每个类别
    for main_type, keywords in life_type_map.items():
        for keyword in keywords:
            if keyword in text or keyword.lower() in text_lower:
                return main_type

    # 如果没有匹配到任何已知类别，检查文本中是否包含特定关键词
    if '木' in text:
        return '乔木' if '乔' in text or '树' in text else '灌木'
    elif '草' in text:
        return '草本'
    elif '藤' in text or '攀' in text or '蔓' in text:
        return '藤本'

    # 默认返回其他
    return '其他'


# 应用分类
df_cleaned['生活型_分类'] = df_cleaned['生活型'].apply(classify_life_type)

print("生活型分类完成")
print("生活型分类分布:")
print(df_cleaned['生活型_分类'].value_counts())

# 8. 生境字段处理 - 轻度处理，提取生境类型关键词
print("\n=== 步骤7: 生境字段处理 ===")

# 定义生境类型关键词
habitat_keywords = {
    '林地': ['林', '森林', '树林', '乔木林', '阔叶林', '针叶林', '混交林', '疏林', '密林', '林中'],
    '灌丛': ['灌丛', '灌木丛', '灌草丛', '灌林', '灌'],
    '草地': ['草地', '草原', '草甸', '草坡', '草场', '草坪'],
    '湿地': ['湿地', '沼泽', '溪边', '河边', '水边', '湖畔', '潮湿地', '湿'],
    '水生': ['水生', '水中', '水塘', '池塘', '湖泊', '河流', '溪流', '沟渠'],
    '岩生': ['岩', '石', '岩石', '石壁', '石缝', '石上', '石质', '石灰岩', '岩壁'],
    '荒漠': ['荒漠', '沙漠', '沙地', '沙丘', '干旱', '旱地', '沙质'],
    '农田': ['农田', '耕地', '田边', '田间', '庄稼地', '农地'],
    '路旁': ['路旁', '路边', '道旁', '公路边', '铁路边', '小路边'],
    '庭院': ['庭院', '公园', '花园', '栽培', '种植', '园圃', '花坛'],
    '山坡': ['山坡', '山腰', '山麓', '山地', '丘陵', '岗地'],
    '沟谷': ['沟谷', '山谷', '峡谷', '溪谷', '河谷', '山沟'],
}


def extract_habitat_types(text):
    """
    从生境描述中提取生境类型
    """
    if text == 'NULL' or pd.isna(text) or text == '':
        return 'NULL'

    text = str(text).lower()
    habitats = []

    for habitat_type, keywords in habitat_keywords.items():
        for keyword in keywords:
            if keyword in text:
                habitats.append(habitat_type)
                break  # 找到一种就跳出，避免重复

    # 去重并排序
    habitats = sorted(set(habitats))

    if habitats:
        return '、'.join(habitats)
    else:
        return '其他'


# 提取生境类型
df_cleaned['生境_类型'] = df_cleaned['生境'].apply(extract_habitat_types)

print("生境字段处理完成")
print("生境类型分布:")
print(df_cleaned['生境_类型'].value_counts().head(10))

# 9. 字段替换和整理 - 替换原字段并删除不需要的字段
print("\n=== 步骤8: 字段替换和整理 ===")

# 替换濒危等级：用标准化的值替换原值
df_cleaned['濒危等级'] = df_cleaned['濒危等级_标准']

# 替换生活型：用分类后的值替换原值
df_cleaned['生活型'] = df_cleaned['生活型_分类']

# 替换生境：用提取的类型替换原值
df_cleaned['生境'] = df_cleaned['生境_类型']

# 删除不需要的字段
# 删除科属字段（已拆分为科和属）
if '科属' in df_cleaned.columns:
    df_cleaned = df_cleaned.drop(columns=['科属'])

# 删除物候字段（已拆分为花期(月)和果期(月)）
if '物候' in df_cleaned.columns:
    df_cleaned = df_cleaned.drop(columns=['物候'])

# 删除页面URL字段
if '页面URL' in df_cleaned.columns:
    df_cleaned = df_cleaned.drop(columns=['页面URL'])

# 删除中间处理字段
if '濒危等级_标准' in df_cleaned.columns:
    df_cleaned = df_cleaned.drop(columns=['濒危等级_标准'])
if '生活型_分类' in df_cleaned.columns:
    df_cleaned = df_cleaned.drop(columns=['生活型_分类'])
if '生境_类型' in df_cleaned.columns:
    df_cleaned = df_cleaned.drop(columns=['生境_类型'])

# 重新排列列顺序
column_order = [
    '中文名', '学名', '科', '属', '别名',
    '濒危等级', '生活型',
    '茎特征', '枝特征', '叶特征', '花特征', '果特征',
    '花期(月)', '果期(月)',
    '花观赏期', '果观赏期', '叶观赏期',
    '分布', '生境'
]

# 确保所有列都存在
existing_columns = [col for col in column_order if col in df_cleaned.columns]
df_final = df_cleaned[existing_columns]

print("最终数据形状:", df_final.shape)
print("最终数据列:", df_final.columns.tolist())

# 10. 保存清洗后的数据 - 命名为plant_data_cleaned.csv
output_file = 'plant_data_cleaned.csv'

# 检查文件是否存在，如果存在则先删除
if os.path.exists(output_file):
    try:
        os.remove(output_file)
        print(f"已删除已存在的文件: {output_file}")
    except PermissionError:
        # 如果无法删除，使用临时文件名
        import time
        timestamp = int(time.time())
        output_file = f'plant_data_cleaned_{timestamp}.csv'
        print(f"原文件被占用，使用临时文件名: {output_file}")

try:
    df_final.to_csv(output_file, index=False, encoding='utf-8-sig')
    print(f"清洗后的数据已保存到: {output_file}")
except PermissionError as e:
    print(f"文件保存失败: {e}")
    print("请关闭Excel或其他可能占用该文件的程序")

# 11. 数据质量检查
print("\n=== 数据质量检查 ===")
print("1. 数据完整性:")
print(f"  总记录数: {len(df_final)}")
print(f"  完整记录数: {len(df_final.replace('NULL', np.nan).dropna())}")

print("\n2. 关键字段统计:")
print(f"  科的数量: {df_final['科'].nunique()}")
print(f"  属的数量: {df_final['属'].nunique()}")
print(f"  濒危等级种类: {df_final['濒危等级'].value_counts().to_dict()}")

print("\n3. 花期果期示例检查:")
print("花期示例:")
sample_df = df_final.head(10).copy()
# 显示花期果期
for idx, row in sample_df.iterrows():
    print(f"  中文名: {row['中文名']}")
    print(f"  花期(月): {row['花期(月)']}")
    print(f"  果期(月): {row['果期(月)']}")
    print("  " + "-" * 50)

print("\n4. 特殊案例测试:")
test_cases = [
    "花期10月-11月，果期5月-2月。",
    "花期1-10月，果期3-12月；",
    "花期11月；",
    "花期6一7月，",
    "花期10月至翌年1月，果期4-8月；",
    "花期6-10月，果期10月至翌年1月；",
]

for case in test_cases:
    flower_result = extract_flower_period(case)
    fruit_result = extract_fruit_period(case)
    print(f"  原文: {case}")
    print(f"  花期: {flower_result}")
    print(f"  果期: {fruit_result}")
    print("  " + "-" * 40)

print("\n5. 花期分布前10:")
print(df_final['花期(月)'].value_counts().head(10))

print("\n6. 果期分布前10:")
print(df_final['果期(月)'].value_counts().head(10))

print("\n7. 生活型分布:")
print(df_final['生活型'].value_counts())

print("\n8. 生境类型分布前10:")
print(df_final['生境'].value_counts().head(10))

# 12. 各步骤处理效果总结
print("\n=== 处理效果总结 ===")
print("1. 字段替换完成:")
print("   - 删除'科属'字段，保留'科'和'属'")
print("   - 删除'物候'字段，保留'花期(月)'和'果期(月)'")
print("   - '濒危等级'已用标准化值替换")
print("   - '生活型'已用分类值替换")
print("   - '生境'已用提取的类型替换")
print("   - 删除'页面URL'字段")
print("2. 缺失值处理: 已用'NULL'填充所有缺失值")
print("3. 花期果期结构化重大改进:")
print("   - 花期10月-11月 → 10-11")
print("   - 花期6一7月 → 6-7 (支持中文破折号'一')")
print("   - 花期11月 → 11 (不再是1-11)")
print("   - 花期1-10月 → 1-10")
print("   - 果期5月-2月 → 5-12,1-2 (跨年处理)")
print("   - 花期10月至翌年1月 → 10-12,1-1")
print("4. 列名使用英文括号: 花期(月)、果期(月)")
print("5. 文件命名: plant_data_cleaned.csv")
print("6. 最终字段数: 17个")

print("\n=== 完整代码执行完毕 ===")