"""向本地 LightDB 写入演示数据（可重复执行，会重建三张 demo 表）。

用法：
    python scripts/seed_demo.py
    python scripts/seed_demo.py --host 127.0.0.1 --port 8898 \
        --user root --password '' --database default

生成：
    demo_customers  20 行
    demo_products   10 行
    demo_orders     60 行
"""
import argparse
import random
from datetime import datetime, timedelta

import pymysql

CITIES = ['北京', '上海', '广州', '深圳', '杭州', '成都', '武汉', '西安']
NAMES = ['张伟', '王芳', '李娜', '刘洋', '陈静', '杨磊', '赵敏', '黄强',
         '周杰', '吴婷', '徐涛', '孙丽', '马超', '朱琳', '胡军', '郭梅',
         '何平', '高翔', '林峰', '罗云']
PRODUCTS = [
    ('机械键盘', '外设', 399.0, 120),
    ('无线鼠标', '外设', 129.0, 300),
    ('27寸显示器', '显示', 1299.0, 45),
    ('USB-C 扩展坞', '配件', 299.0, 80),
    ('固态硬盘 1TB', '存储', 599.0, 60),
    ('降噪耳机', '音频', 899.0, 35),
    ('笔记本支架', '配件', 89.0, 200),
    ('摄像头 1080P', '外设', 249.0, 75),
    ('移动电源', '配件', 199.0, 150),
    ('桌面音箱', '音频', 499.0, 40),
]


def seed(host, port, user, password, database):
    random.seed(7)
    now = datetime.now()  # noqa: DTZ005 - 引擎 DATETIME 接受本地时间字符串

    def ts(days=0):
        return (now - timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')

    conn = pymysql.connect(host=host, port=port, user=user,
                           password=password, database=database or None,
                           autocommit=True, charset='utf8mb4')
    try:
        cur = conn.cursor()
        for table in ('demo_orders', 'demo_products', 'demo_customers'):
            cur.execute('DROP TABLE IF EXISTS ' + table)
        cur.execute('CREATE TABLE demo_customers ('
                    'id INT PRIMARY KEY AUTO_INCREMENT, '
                    'name VARCHAR(50) NOT NULL, city VARCHAR(30), '
                    'level INT, created_at DATETIME)')
        cur.execute('CREATE TABLE demo_products ('
                    'id INT PRIMARY KEY AUTO_INCREMENT, '
                    'name VARCHAR(60) NOT NULL, category VARCHAR(30), '
                    'price DOUBLE, stock INT)')
        cur.execute('CREATE TABLE demo_orders ('
                    'id INT PRIMARY KEY AUTO_INCREMENT, '
                    'customer_id INT, product_id INT, qty INT, '
                    'amount DOUBLE, created_at DATETIME)')

        for i, name in enumerate(NAMES):
            cur.execute(
                'INSERT INTO demo_customers(name, city, level, created_at) '
                'VALUES (%s,%s,%s,%s)',
                (name, CITIES[i % len(CITIES)],
                 random.choice([1, 1, 2, 2, 3]),
                 ts(random.randint(0, 200))))
        for name, category, price, stock in PRODUCTS:
            cur.execute(
                'INSERT INTO demo_products(name, category, price, stock) '
                'VALUES (%s,%s,%s,%s)', (name, category, price, stock))
        for _ in range(60):
            customer = random.randint(1, len(NAMES))
            product = random.randint(1, len(PRODUCTS))
            qty = random.randint(1, 4)
            price = PRODUCTS[product - 1][2]
            cur.execute(
                'INSERT INTO demo_orders(customer_id, product_id, qty, '
                'amount, created_at) VALUES (%s,%s,%s,%s,%s)',
                (customer, product, qty, round(price * qty, 2),
                 ts(random.randint(0, 90))))

        for table in ('demo_customers', 'demo_products', 'demo_orders'):
            cur.execute('SELECT COUNT(*) FROM ' + table)
            print(table, cur.fetchone()[0])
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description='写入 LightDB 演示数据')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8898)
    parser.add_argument('--user', default='root')
    parser.add_argument('--password', default='')
    parser.add_argument('--database', default='default')
    args = parser.parse_args()
    seed(args.host, args.port, args.user, args.password, args.database)


if __name__ == '__main__':
    main()
