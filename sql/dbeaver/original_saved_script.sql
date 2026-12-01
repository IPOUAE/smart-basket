SELECT COUNT(*) AS total_orders
FROM orders;

SELECT name 
FROM sqlite_master
WHERE type = 'table';

PRAGMA database_list;


SELECT COUNT(*) AS total_orders
FROM orders;

SELECT *
FROM orders 
LIMIT 10;

SELECT COUNT (*) AS delivered_orders 
FROM orders
WHERE order_status = 'delivered';

SELECT 
   order_status,
   COUNT(*) AS total_orders 
FROM orders 
GROUP BY order_status;

SELECT
    ROUND(
        100.0 * SUM(
            CASE 
            	WHEN order_status = 'canceled' THEN 1
            	ELSE 0
            END
        ) / COUNT(*),
        2
     ) AS cancellation_rate 
  FROM orders ;

SELECT 
    ROUND(
        100.0 * SUM(
           CASE 
           	   WHEN order_status = 'delivered' THEN 1 
           	   ELSE 0
           END
        ) / COUNT(*),
        2
       ) AS delivery_rate 
FROM orders;



SELECT 
     COUNT (*) AS total_orders,
          SUM(
              CASE 
              	  WHEN order_status = 'canceled'
                  OR order_status = 'unavailable'
              	   THEN 1 
              	   ELSE 0
                END
            ) AS problem_orders,
                ROUND(
          100.0 * SUM(
             CASE 
             	WHEN order_status = 'canceled'
             	OR order_status = 'unavailable'
              THEN 1
              ELSE 0
             END
          )  / COUNT(*),
           2
         ) AS problem_rate
FROM orders;
           



             

      


 
             




















