-- 江安校区演示数据。先执行 schema.sql、seed.sql，再执行本文件一次。
-- 使用遇错即停的客户端。饭局、报名和评价为演示数据。
SET NAMES utf8mb4 COLLATE utf8mb4_0900_as_cs;
SET SESSION time_zone = '+08:00';
SET SESSION sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
USE `campus_dining_partner`;

CREATE TEMPORARY TABLE jiang_seed_guard (
  valid BOOLEAN NOT NULL,
  CONSTRAINT ck_jiang_requires_base_seed CHECK (valid = TRUE)
);
INSERT INTO jiang_seed_guard
SELECT (SELECT COUNT(*) FROM canteens WHERE (canteen_id, canteen_name) IN
          ((1, '第一食堂'), (2, '第二食堂'), (3, '第三食堂'))) = 3
   AND (SELECT COUNT(*) FROM canteens WHERE canteen_id BETWEEN 4 AND 8) = 0
   AND (SELECT COUNT(*) FROM stalls WHERE (stall_id, canteen_id, stall_name) IN
          ((1, 1, '家常小炒'), (2, 1, '麻辣香锅'), (3, 2, '素食轻食'),
           (4, 2, '面点早餐'), (5, 3, '夜宵砂锅'), (6, 3, '特色盖饭'))) = 6
   AND (SELECT COUNT(*) FROM stalls WHERE stall_id BETWEEN 7 AND 32) = 0
   AND (SELECT COUNT(*) FROM taste_tags WHERE (tag_id, tag_name) IN
          ((1, '清淡'), (2, '香辣'), (3, '麻辣'), (4, '甜口'), (5, '咸鲜'), (6, '素食'))) = 6
   AND (SELECT COUNT(*) FROM taste_tags WHERE tag_id IN (7, 8) OR tag_name IN ('糖醋', '孜然')) = 0
   AND (SELECT COUNT(*) FROM users WHERE (user_id, username) IN
          ((1, 'alice'), (2, 'bob'), (3, 'carol'), (4, 'dave'),
           (5, 'erin'), (6, 'frank'), (7, 'grace'), (8, 'heidi'))) = 8;
DROP TEMPORARY TABLE jiang_seed_guard;

-- ALTER TABLE 会隐式提交。若后续数据写入失败，修正原因后可从此处续跑。
SET @change_tag_constraint = IF(EXISTS (
  SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'taste_tags'
    AND CONSTRAINT_NAME = 'ck_taste_tags_jiang_name' AND CONSTRAINT_TYPE = 'CHECK' AND ENFORCED = 'YES'
), 'DO 0', CONCAT(
  'ALTER TABLE taste_tags DROP CHECK ck_taste_tags_name, ',
  'ADD CONSTRAINT ck_taste_tags_jiang_name CHECK (tag_name IN ',
  '(''清淡'', ''香辣'', ''麻辣'', ''甜口'', ''咸鲜'', ''素食'', ''糖醋'', ''孜然'')) ENFORCED'
));
PREPARE change_tag_constraint FROM @change_tag_constraint;
EXECUTE change_tag_constraint;
DEALLOCATE PREPARE change_tag_constraint;

SET @seed_day = CURRENT_DATE();
SET @event_created = TIMESTAMP(DATE_SUB(@seed_day, INTERVAL 7 DAY), '09:00:00');
SET @participant_joined = DATE_ADD(@event_created, INTERVAL 1 DAY);
SET @favorite_at = DATE_ADD(@event_created, INTERVAL 2 DAY);
START TRANSACTION;

UPDATE canteens SET canteen_name = '西园一餐厅' WHERE canteen_id = 1;
UPDATE canteens SET canteen_name = '西园二餐厅' WHERE canteen_id = 2;
UPDATE canteens SET canteen_name = '东园三餐厅' WHERE canteen_id = 3;
INSERT INTO canteens (canteen_id, canteen_name) VALUES
  (4, '西园小吃城'), (5, '牛肉馆'), (6, '馨苑美食广场'), (7, '清真食堂'), (8, '馨苑食府');

UPDATE stalls SET stall_name = '一餐一楼家常套饭' WHERE stall_id = 1;
UPDATE stalls SET stall_name = '一餐二楼小炒干锅' WHERE stall_id = 2;
UPDATE stalls SET stall_name = '二餐一楼冒菜窗口' WHERE stall_id = 3;
UPDATE stalls SET stall_name = '二餐二楼小盘菜' WHERE stall_id = 4;
UPDATE stalls SET stall_name = '三餐砂锅米线' WHERE stall_id = 5;
UPDATE stalls SET stall_name = '三餐黄焖鸡' WHERE stall_id = 6;
INSERT INTO stalls (stall_id, canteen_id, stall_name) VALUES
  (7, 1, '一餐刀削面'), (8, 1, '一餐钵钵鸡'), (9, 1, '一餐焖饭打卤面'),
  (10, 2, '二餐现炒窗口'), (11, 2, '二餐卤菜自选'), (12, 2, '二餐汤品蹄花'), (13, 2, '二餐自选蒸菜'),
  (14, 3, '三餐巴蜀风小炒'), (15, 3, '三餐湘鄂风味'), (16, 3, '三餐港粤煲仔饭'),
  (17, 3, '三餐淮鲁风味'), (18, 3, '三餐番茄麻辣烫'),
  (19, 4, '小吃城砂锅米线'), (20, 4, '小吃城水饺抄手'), (21, 4, '小吃城铁板烧'),
  (22, 4, '小吃城干锅'), (23, 4, '小吃城面食粉类'),
  (24, 5, '牛肉馆招牌牛肉面'), (25, 5, '牛肉馆凉菜'),
  (26, 6, '美广生滚粥'), (27, 6, '美广担担面'), (28, 6, '美广韩国拌饭'), (29, 6, '美广蛋烘糕冰浆'),
  (30, 7, '清真手抓饭'), (31, 7, '清真拉面大盘面'), (32, 8, '馨苑点菜川菜粤菜');
INSERT INTO taste_tags (tag_id, tag_name) VALUES (7, '糖醋'), (8, '孜然');

-- 每次插入后读取当前连接生成的主键。变量后缀沿用草稿中的编号。
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (2, 10, '二餐现炒窗口拼桌', TIMESTAMP(DATE_SUB(@seed_day, INTERVAL 1 DAY), '18:00:00'), 4, '回锅肉、盐煎肉、小煎鸡，现炒窗口四人桌', @event_created);
SET @jiang_13 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (3, 21, '小吃城铁板烧夜宵', TIMESTAMP(DATE_SUB(@seed_day, INTERVAL 2 DAY), '21:00:00'), 3, '小吃城铁板烧自选，晚课后的深夜食堂', @event_created);
SET @jiang_14 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (4, 8, '一餐钵钵鸡午餐', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 1 DAY), '11:30:00'), 5, '藤椒红油双拼钵钵鸡，配鸡丝凉面', @event_created);
SET @jiang_15 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (5, 20, '水饺抄手二人桌', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 1 DAY), '12:30:00'), 2, '小吃城红汤抄手加清汤水饺', @event_created);
SET @jiang_16 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (6, 14, '东园巴蜀风晚餐', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 2 DAY), '18:30:00'), 4, '水煮牛肉加酸辣巴沙鱼', @event_created);
SET @jiang_17 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (7, 26, '美广生滚粥午餐', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 2 DAY), '12:00:00'), 3, '生滚粥加蛋烘糕收尾', @event_created);
SET @jiang_18 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (8, 24, '牛肉面大桌拼', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 3 DAY), '19:00:00'), 6, '招牌牛肉面加凉菜拼盘，六人局', @event_created);
SET @jiang_19 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (1, 9, '一餐早餐焖饭局', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 3 DAY), '08:00:00'), 2, '锅边馍豆浆加焖饭，早八前的能量局', @event_created);
SET @jiang_20 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (2, 23, '夜宵米线局', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 4 DAY), '22:00:00'), 4, '下晚课后吃一碗砂锅米线', @event_created);
SET @jiang_21 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (3, 11, '二餐卤菜午餐', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 4 DAY), '12:30:00'), 3, '卤菜自选加糖醋味小盘菜', @event_created);
SET @jiang_22 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (4, 16, '港粤煲仔饭晚餐', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 5 DAY), '18:00:00'), 4, '东园三餐港粤汇煲仔饭局', @event_created);
SET @jiang_23 = LAST_INSERT_ID();
INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, description, created_at) VALUES
  (5, 30, '清真手抓饭午餐', TIMESTAMP(DATE_ADD(@seed_day, INTERVAL 5 DAY), '13:00:00'), 3, '手抓饭加烤鸡腿，清真食堂体验局', @event_created);
SET @jiang_24 = LAST_INSERT_ID();

-- 发起人的报名由触发器生成。
INSERT INTO registrations (event_id, user_id, registration_status, last_joined_at, last_exited_at) VALUES
  (@jiang_13, 4, 'JOINED', @participant_joined, NULL), (@jiang_13, 6, 'JOINED', @participant_joined, NULL),
  (@jiang_14, 7, 'JOINED', @participant_joined, NULL),
  (@jiang_15, 2, 'JOINED', @participant_joined, NULL), (@jiang_15, 8, 'JOINED', @participant_joined, NULL),
  (@jiang_16, 1, 'JOINED', @participant_joined, NULL),
  (@jiang_17, 3, 'JOINED', @participant_joined, NULL), (@jiang_17, 2, 'JOINED', @participant_joined, NULL),
  (@jiang_18, 8, 'JOINED', @participant_joined, NULL),
  (@jiang_19, 1, 'JOINED', @participant_joined, NULL), (@jiang_19, 5, 'JOINED', @participant_joined, NULL),
  (@jiang_19, 6, 'JOINED', @participant_joined, NULL),
  (@jiang_21, 5, 'JOINED', @participant_joined, NULL),
  (@jiang_22, 6, 'JOINED', @participant_joined, NULL), (@jiang_22, 4, 'JOINED', @participant_joined, NULL),
  (@jiang_23, 7, 'JOINED', @participant_joined, NULL), (@jiang_23, 1, 'JOINED', @participant_joined, NULL),
  (@jiang_24, 2, 'JOINED', @participant_joined, NULL),
  (@jiang_24, 8, 'EXITED', @participant_joined, DATE_ADD(@participant_joined, INTERVAL 1 HOUR));

INSERT INTO user_taste_preferences (user_id, tag_id) VALUES
  (1, 7), (2, 8), (2, 4), (3, 7), (3, 5), (4, 8), (5, 2), (5, 7),
  (6, 8), (6, 4), (7, 7), (7, 4), (8, 8), (8, 6) AS incoming
ON DUPLICATE KEY UPDATE tag_id = incoming.tag_id;

INSERT INTO event_taste_tags (event_id, tag_id) VALUES
  (@jiang_13, 2), (@jiang_13, 5), (@jiang_14, 2), (@jiang_14, 8),
  (@jiang_15, 2), (@jiang_15, 3), (@jiang_16, 2), (@jiang_16, 5),
  (@jiang_17, 3), (@jiang_18, 1), (@jiang_18, 4), (@jiang_19, 5),
  (@jiang_20, 1), (@jiang_21, 2), (@jiang_22, 5), (@jiang_22, 7),
  (@jiang_23, 5), (@jiang_24, 5), (@jiang_24, 8);

INSERT INTO stall_favorites (user_id, stall_id, favorited_at) VALUES
  (1, 20, @favorite_at), (1, 26, @favorite_at), (2, 10, @favorite_at), (2, 14, @favorite_at),
  (3, 24, @favorite_at), (3, 19, @favorite_at), (4, 16, @favorite_at), (4, 28, @favorite_at),
  (5, 31, @favorite_at), (5, 30, @favorite_at), (6, 21, @favorite_at), (6, 23, @favorite_at),
  (7, 27, @favorite_at), (7, 29, @favorite_at), (8, 12, @favorite_at), (8, 22, @favorite_at);

INSERT INTO event_reviews (event_id, user_id, rating, content, reviewed_at) VALUES
  (@jiang_13, 4, 5, '现炒窗口名不虚传，回锅肉下饭一绝。', TIMESTAMP(DATE_SUB(@seed_day, INTERVAL 1 DAY), '19:30:00')),
  (@jiang_13, 6, 4, '锅气足，排队二十分钟略久。', TIMESTAMP(DATE_SUB(@seed_day, INTERVAL 1 DAY), '20:00:00')),
  (@jiang_14, 7, 5, '铁板烧自选加砂锅米线，夜宵天花板。', TIMESTAMP(DATE_SUB(@seed_day, INTERVAL 2 DAY), '22:30:00'));

COMMIT;
