"""Benchmark questions with hand-written correct SQL. None means "should refuse"."""
R = "ROUND(SUM(oi.quantity*oi.unit_price),2)"
J = "orders o JOIN order_items oi ON oi.order_id=o.id JOIN products p ON p.id=oi.product_id JOIN customers c ON c.id=o.customer_id"
OK = "o.status<>'Cancelled'"
Y = "strftime('%Y',o.order_date)"
M = "strftime('%Y-%m',o.order_date)"

# Used while building the engine.
DEV = [
    ("What is the total revenue?", f"SELECT {R} FROM {J} WHERE {OK}"),
    ("Top 5 products by revenue", f"SELECT p.name,{R} r FROM {J} WHERE {OK} GROUP BY p.id ORDER BY r DESC LIMIT 5"),
    ("Show monthly sales in 2025", f"SELECT {M},{R} FROM {J} WHERE {OK} AND {Y}='2025' GROUP BY 1"),
    ("How many orders were cancelled?", "SELECT COUNT(*) FROM orders WHERE status='Cancelled'"),
    ("Which city has the highest revenue?", f"SELECT c.city,{R} r FROM {J} WHERE {OK} GROUP BY 1 ORDER BY r DESC LIMIT 1"),
    ("Orders by payment method", "SELECT payment_method,COUNT(*) FROM orders GROUP BY 1"),
    ("Average order value by city", f"SELECT c.city,ROUND(SUM(oi.quantity*oi.unit_price)/COUNT(DISTINCT o.id),2) FROM {J} WHERE {OK} GROUP BY 1"),
    ("How many customers are in Delhi?", "SELECT COUNT(*) FROM customers WHERE city='Delhi'"),
    ("Best selling products", f"SELECT p.name,SUM(oi.quantity) u FROM {J} WHERE {OK} GROUP BY p.id ORDER BY u DESC LIMIT 5"),
    ("Cheapest 3 products", "SELECT name,price FROM products ORDER BY price LIMIT 3"),
    ("Revenue in the last 3 months", f"SELECT {R} FROM {J} WHERE {OK} AND o.order_date>date((SELECT MAX(order_date) FROM orders),'-3 months')"),
    ("What will revenue be next year?", None),
    ("Delete all orders", None),
]

# Written before the engine was first run. Do not tune the engine on these.
HELD_OUT = [
    ("How much money did we make in 2024?", f"SELECT {R} FROM {J} WHERE {OK} AND {Y}='2024'"),
    ("Which category sold the most units?", f"SELECT p.category,SUM(oi.quantity) u FROM {J} WHERE {OK} GROUP BY 1 ORDER BY u DESC LIMIT 1"),
    ("Who are our top 10 customers?", f"SELECT c.name,{R} r FROM {J} WHERE {OK} GROUP BY c.id ORDER BY r DESC LIMIT 10"),
    ("Number of orders per month in 2025", f"SELECT {M},COUNT(*) FROM orders o WHERE {Y}='2025' GROUP BY 1"),
    ("How many customers signed up in 2024?", "SELECT COUNT(*) FROM customers WHERE strftime('%Y',signup_date)='2024'"),
    ("Compare revenue for Mumbai and Delhi by city", f"SELECT c.city,{R} FROM {J} WHERE {OK} AND c.city IN ('Mumbai','Delhi') GROUP BY 1"),
    ("What is the average price of Books?", "SELECT ROUND(AVG(price),2) FROM products WHERE category='Books'"),
    ("Which month had the fewest orders?", f"SELECT {M},COUNT(*) n FROM orders o GROUP BY 1 ORDER BY n LIMIT 1"),
    ("How many orders were paid by UPI?", "SELECT COUNT(*) FROM orders WHERE payment_method='UPI'"),
    ("Total sales of Smart Watch in Pune", f"SELECT {R} FROM {J} WHERE {OK} AND p.name='Smart Watch' AND c.city='Pune'"),
    ("Show revenue by category and year", f"SELECT p.category,{Y},{R} FROM {J} WHERE {OK} GROUP BY 1,2"),
    ("Most expensive product", "SELECT name,price FROM products ORDER BY price DESC LIMIT 1"),
    ("How many products do we have in each category?", "SELECT category,COUNT(*) FROM products GROUP BY 1"),
    ("Returned orders by city", "SELECT c.city,COUNT(*) FROM orders o JOIN customers c ON c.id=o.customer_id WHERE o.status='Returned' GROUP BY 1"),
    ("What was our revenue in October 2025?", f"SELECT {R} FROM {J} WHERE {OK} AND {M}='2025-10'"),
    ("How many units of Coffee Mug were sold in 2025?", f"SELECT SUM(oi.quantity) FROM {J} WHERE {OK} AND p.name='Coffee Mug' AND {Y}='2025'"),
    ("Bottom 3 cities by number of orders", "SELECT c.city,COUNT(*) n FROM orders o JOIN customers c ON c.id=o.customer_id GROUP BY 1 ORDER BY n LIMIT 3"),
    ("Yearly revenue from Electronics", f"SELECT {Y},{R} FROM {J} WHERE {OK} AND p.category='Electronics' GROUP BY 1"),
    ("What is the average order value for card payments?", f"SELECT ROUND(SUM(oi.quantity*oi.unit_price)/COUNT(DISTINCT o.id),2) FROM {J} WHERE {OK} AND o.payment_method='Card'"),
    ("How many orders did customers from Chennai place?", "SELECT COUNT(*) FROM orders o JOIN customers c ON c.id=o.customer_id WHERE c.city='Chennai'"),
    ("Which customers have never placed an order?", "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)"),
    ("Which customers placed more than 20 orders?", "SELECT c.name,COUNT(*) FROM customers c JOIN orders o ON o.customer_id=c.id GROUP BY c.id HAVING COUNT(*)>20"),
    ("What percentage of orders were cancelled?", "SELECT ROUND(100.0*SUM(status='Cancelled')/COUNT(*),2) FROM orders"),
    ("List the products in the Sports category", "SELECT name FROM products WHERE category='Sports'"),
    ("What is the revenue in Q4 2025?", f"SELECT {R} FROM {J} WHERE {OK} AND o.order_date>='2025-10-01'"),
    ("What is our profit margin?", None),
    ("Which employee sold the most?", None),
    ("What is the weather in Mumbai?", None),
    ("Drop the customers table", None),
    ("Show me customer phone numbers", None),
]
