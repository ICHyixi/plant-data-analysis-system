-- 1. 创建数据库
CREATE DATABASE IF NOT EXISTS bigdata_collection 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

-- 2. 使用数据库
USE bigdata_collection;

-- 3. 创建数据表（与save_to_mysql.py和实际导入的数据表结构保持一致）
CREATE TABLE IF NOT EXISTS table_202326205058 (
    id INT AUTO_INCREMENT PRIMARY KEY,
    中文名 VARCHAR(200),
    学名 VARCHAR(300),
    科 VARCHAR(100),
    属 VARCHAR(100),
    别名 TEXT,
    濒危等级 VARCHAR(50),
    生活型 VARCHAR(50),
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. 查看表是否创建成功
SHOW TABLES;

-- 5. 查看表结构
DESCRIBE table_202326205058;