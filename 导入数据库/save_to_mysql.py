# save_to_mysql.py - 将CSV数据写入MySQL数据库
import csv
import pymysql
from pymysql import MySQLError
import os


def connect_to_database():
    """连接到MySQL数据库"""
    try:
        # ⚠️⚠️⚠️ MySQL连接信息 ⚠️⚠️⚠️
        # 确保连接到正确的数据库
        connection = pymysql.connect(
            host='localhost',
            user='root',  # MySQL用户名
            password='123456',  # MySQL密码
            database='bigdata_collection',  # 数据库名 - 期末作业下面的这个
            charset='utf8mb4',  # 字符集
            cursorclass=pymysql.cursors.DictCursor  # 可选：返回字典格式
        )

        # 验证连接的是哪个数据库
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE() as db_name")
        result = cursor.fetchone()
        current_db = result['db_name'] if isinstance(result, dict) else result[0]

        print(f"✅ 成功连接到MySQL数据库: {current_db}")

        cursor.close()
        return connection

    except MySQLError as e:
        print(f"❌ 连接失败: {e}")
        print("请检查：")
        print("1. MySQL服务是否启动")
        print("2. 用户名密码是否正确")
        print("3. 数据库是否存在")
        return None


def get_table_structure(cursor, table_name):
    """获取表结构"""
    try:
        cursor.execute(f"DESCRIBE {table_name}")
        columns = cursor.fetchall()
        print(f"\n📋 表 {table_name} 的列结构:")
        for col in columns:
            print(f"  列名: {col['Field']}, 类型: {col['Type']}, 是否为空: {col['Null']}")
        return [col['Field'] for col in columns]
    except Exception as e:
        print(f"❌ 获取表结构失败: {e}")
        return None


def main():
    """主函数"""
    csv_file = "plant_data_cleaned.csv"  # CSV文件名
    table_name = "table_202326205058"

    print("=" * 60)
    print("🎯 数据导入到: 期末作业 -> bigdata_collection")
    print(f"CSV文件: {csv_file}")
    print(f"目标表: {table_name}")
    print("=" * 60)

    # 1. 连接到数据库
    print("\n步骤1: 连接数据库...")
    connection = connect_to_database()
    if not connection:
        return

    cursor = None
    try:
        cursor = connection.cursor()

        # 2. 检查表是否存在并获取表结构
        print(f"\n步骤2: 检查表 {table_name} 是否存在...")
        cursor.execute(f"SHOW TABLES LIKE '{table_name}'")
        table_exists = cursor.fetchone()

        if not table_exists:
            print(f"⚠️ 表 {table_name} 不存在，将自动创建...")
            # 创建表的SQL - 修改列名以匹配CSV文件
            create_sql = f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                id INT AUTO_INCREMENT PRIMARY KEY,
                中文名 VARCHAR(100),
                学名 VARCHAR(200),
                科 VARCHAR(100),
                属 VARCHAR(100),
                别名 TEXT,
                濒危等级 VARCHAR(50),
                生活型 TEXT,
                茎特征 TEXT,
                枝特征 TEXT,
                叶特征 TEXT,
                花特征 TEXT,
                果特征 TEXT,
                花期_月 VARCHAR(100),
                果期_月 VARCHAR(100),
                花观赏期 VARCHAR(100),
                果观赏期 VARCHAR(100),
                叶观赏期 VARCHAR(100),
                分布 TEXT,
                生境 TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
            cursor.execute(create_sql)
            print(f"✅ 表 {table_name} 创建成功")
        else:
            print(f"✅ 表 {table_name} 已存在")

            # 获取现有表结构
            existing_columns = get_table_structure(cursor, table_name)
            if existing_columns:
                print(f"\n📊 表中现有的列: {existing_columns}")

            # 询问是否清空表
            print("\n❓ 表已存在，是否清空现有数据？")
            print("   1. 保留现有数据，继续追加")
            print("   2. 清空表，重新导入")
            choice = input("请选择 (1/2, 默认1): ").strip()

            if choice == "2":
                cursor.execute(f"TRUNCATE TABLE {table_name}")
                print(f"✅ 表 {table_name} 已清空")

        # 3. 读取CSV文件
        print("\n步骤3: 读取CSV文件...")
        data = []
        try:
            with open(csv_file, 'r', encoding='utf-8-sig') as file:
                csv_reader = csv.DictReader(file)
                csv_columns = csv_reader.fieldnames
                print(f"📋 CSV文件列: {csv_columns}")

                for row in csv_reader:
                    # 跳过完全空白的行
                    if not any(row.values()):
                        continue
                    # 处理空值
                    cleaned_row = {k: (v if v != '' else None) for k, v in row.items()}
                    data.append(cleaned_row)

                    # 显示前几行的处理情况
                    if len(data) <= 3:
                        print(f"   示例处理: {cleaned_row.get('中文名', 'N/A')}")

            print(f"✅ 成功读取 {len(data)} 条有效记录")
        except Exception as e:
            print(f"❌ 读取CSV失败: {e}")
            print(f"请确认文件 {csv_file} 在当前目录")
            print(f"当前工作目录: {os.getcwd()}")
            # 列出当前目录文件
            files = [f for f in os.listdir('.') if f.endswith('.csv')]
            print(f"当前目录中的CSV文件: {files}")
            return

        if len(data) == 0:
            print("❌ CSV文件中没有有效数据")
            return

        # 4. 根据表结构准备插入数据
        print("\n步骤4: 准备插入数据...")

        # 获取最终的表结构
        cursor.execute(f"DESCRIBE {table_name}")
        table_columns = [col['Field'] for col in cursor.fetchall()]
        print(f"📋 数据库表列: {table_columns}")

        # 过滤掉id和created_at列（自动生成）
        insert_columns = [col for col in table_columns if col not in ['id', 'created_at']]
        print(f"📋 将要插入的列: {insert_columns}")

        # 创建CSV列到数据库列的映射
        column_mapping = {
            '中文名': '中文名',
            '学名': '学名',
            '科': '科',
            '属': '属',
            '别名': '别名',
            '濒危等级': '濒危等级',
            '生活型': '生活型',
            '茎特征': '茎特征',
            '枝特征': '枝特征',
            '叶特征': '叶特征',
            '花特征': '花特征',
            '果特征': '果特征',
            '花期(月)': '花期_月',  # 特殊处理括号
            '果期(月)': '果期_月',  # 特殊处理括号
            '花观赏期': '花观赏期',
            '果观赏期': '果观赏期',
            '叶观赏期': '叶观赏期',
            '分布': '分布',
            '生境': '生境'
        }

        placeholders = ', '.join(['%s'] * len(insert_columns))
        columns_str = ', '.join(insert_columns)
        insert_sql = f"INSERT INTO {table_name} ({columns_str}) VALUES ({placeholders})"

        success_count = 0
        error_count = 0

        # 5. 逐条插入数据
        print(f"\n正在导入数据到: bigdata_collection.{table_name}")
        for i, row in enumerate(data, 1):
            # 构建插入值，根据映射转换列名
            values = []
            for col in insert_columns:
                # 找到对应的CSV列名
                csv_col = None
                for key, value in column_mapping.items():
                    if value == col:
                        csv_col = key
                        break

                if csv_col:
                    values.append(row.get(csv_col, None))
                else:
                    values.append(None)

            # 调试：显示第一条记录的转换
            if i == 1:
                print(f"🔍 第一条数据转换示例:")
                for col_idx, col_name in enumerate(insert_columns):
                    print(f"  {col_name}: {values[col_idx]}")

            try:
                cursor.execute(insert_sql, values)
                success_count += 1

                # 显示进度
                if i % 10 == 0:
                    print(f"  ⏳ 已处理 {i}/{len(data)} 条记录...")

            except MySQLError as e:
                error_count += 1
                # 只显示前3个错误
                if error_count <= 3:
                    print(f"  ❌ 第{i}条记录插入失败: {e}")
                    print(f"     数据: {row.get('中文名', 'N/A')}")
                    # 显示具体数值
                    for col_idx, col_name in enumerate(insert_columns):
                        print(f"     {col_name}: {values[col_idx]}")

        # 6. 提交事务
        connection.commit()

        print("\n" + "=" * 60)
        print("🎉 数据导入完成!")
        print(f"📊 统计信息:")
        print(f"   成功: {success_count} 条")
        print(f"   失败: {error_count} 条")
        print(f"   总计: {len(data)} 条")
        print("=" * 60)

        # 7. 验证数据并打印前几条
        if success_count > 0:
            print("\n步骤5: 验证数据并展示样本...")

            # 获取总记录数
            cursor.execute(f"SELECT COUNT(*) as total FROM {table_name}")
            result = cursor.fetchone()
            count = result['total'] if isinstance(result, dict) else result[0]
            print(f"✅ 数据库表中现有 {count} 条记录")

            # 打印前5条数据
            print("\n📋 前5条数据样本:")
            cursor.execute(f"SELECT * FROM {table_name} ORDER BY id LIMIT 5")
            sample_data = cursor.fetchall()

            for i, row in enumerate(sample_data, 1):
                print(f"\n--- 第{i}条记录 ---")
                for key, value in row.items():
                    if value and len(str(value)) > 50:
                        print(f"{key}: {str(value)[:50]}...")
                    else:
                        print(f"{key}: {value}")

            # 显示数据预览
            print("\n" + "=" * 60)
            print(f"✅ 数据已成功导入到: bigdata_collection.{table_name}")
            print("=" * 60)

    except MySQLError as e:
        print(f"❌ 操作失败: {e}")
        connection.rollback()
    except Exception as e:
        print(f"❌ 发生未知错误: {e}")
        print(f"错误详情: {str(e)}")
        import traceback
        traceback.print_exc()
        connection.rollback()
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
            print("\n🔌 数据库连接已关闭")


if __name__ == "__main__":
    main()