-- IELTS Odyssey - MySQL 8.0.16+ schema (utf8mb4, InnoDB)
-- Run:  mysql -u root -p < database/schema.sql      (or: python -m app.scripts.init_db)
CREATE DATABASE IF NOT EXISTS ielts_odyssey CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE ielts_odyssey;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS revoked_tokens, site_settings, activity_log, plan_tasks, study_plans, user_progress,
  bookmarks, ielts_performance, mock_test_bookings, mock_tests, practice_tests, study_resources,
  ielts_modules, user_profiles, users;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE users (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  name          VARCHAR(100) NOT NULL,
  email         VARCHAR(150) NOT NULL,
  username      VARCHAR(50)  NULL,
  password_hash VARCHAR(100) NOT NULL,
  role          ENUM('student','teacher','admin') NOT NULL DEFAULT 'student',
  is_active     TINYINT(1)   NOT NULL DEFAULT 1,
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_users_email    UNIQUE (email),
  CONSTRAINT uq_users_username UNIQUE (username)
) ENGINE=InnoDB;

-- Student-specific data is kept apart from the login table (1:1 with users)
CREATE TABLE user_profiles (
  user_id            INT PRIMARY KEY,
  has_previous_ielts TINYINT(1)   NOT NULL DEFAULT 0,
  previous_overall   DECIMAL(2,1) NULL,
  listening_band     DECIMAL(2,1) NULL,
  reading_band       DECIMAL(2,1) NULL,
  writing_band       DECIMAL(2,1) NULL,
  speaking_band      DECIMAL(2,1) NULL,
  target_band        DECIMAL(2,1) NULL,
  test_date          DATE NULL,
  prep_level         ENUM('Beginner','Intermediate','Upper-Intermediate','Advanced') NULL,
  daily_study_hours  DECIMAL(3,1) NULL,
  updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_profile_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_prof_bands CHECK (
    (previous_overall IS NULL OR (previous_overall BETWEEN 0 AND 9 AND previous_overall*2 = FLOOR(previous_overall*2))) AND
    (listening_band   IS NULL OR (listening_band   BETWEEN 0 AND 9 AND listening_band*2   = FLOOR(listening_band*2))) AND
    (reading_band     IS NULL OR (reading_band     BETWEEN 0 AND 9 AND reading_band*2     = FLOOR(reading_band*2))) AND
    (writing_band     IS NULL OR (writing_band     BETWEEN 0 AND 9 AND writing_band*2     = FLOOR(writing_band*2))) AND
    (speaking_band    IS NULL OR (speaking_band    BETWEEN 0 AND 9 AND speaking_band*2    = FLOOR(speaking_band*2))) AND
    (target_band      IS NULL OR (target_band      BETWEEN 0 AND 9 AND target_band*2      = FLOOR(target_band*2)))),
  CONSTRAINT chk_prof_hours CHECK (daily_study_hours IS NULL OR daily_study_hours BETWEEN 0.5 AND 16)
) ENGINE=InnoDB;

CREATE TABLE ielts_modules (
  id   TINYINT PRIMARY KEY,
  name VARCHAR(20) NOT NULL UNIQUE
) ENGINE=InnoDB;
INSERT INTO ielts_modules (id, name) VALUES (1,'Listening'),(2,'Reading'),(3,'Writing'),(4,'Speaking');

CREATE TABLE study_resources (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  module_id   TINYINT NOT NULL,
  title       VARCHAR(200) NOT NULL,
  res_type    ENUM('Video','Notes','Study material','Practice') NOT NULL,
  url         VARCHAR(500) NULL,
  description TEXT NULL,
  created_by  INT NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_res_module  FOREIGN KEY (module_id)  REFERENCES ielts_modules(id),
  CONSTRAINT fk_res_creator FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_res_module_type (module_id, res_type)
) ENGINE=InnoDB;

CREATE TABLE practice_tests (
  id               INT AUTO_INCREMENT PRIMARY KEY,
  module_id        TINYINT NOT NULL,
  title            VARCHAR(200) NOT NULL,
  duration_minutes INT NOT NULL,
  url              VARCHAR(500) NULL,
  created_by       INT NULL,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_pt_module  FOREIGN KEY (module_id)  REFERENCES ielts_modules(id),
  CONSTRAINT fk_pt_creator FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT chk_pt_duration CHECK (duration_minutes BETWEEN 1 AND 600)
) ENGINE=InnoDB;

CREATE TABLE mock_tests (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  test_date  DATE NOT NULL,
  start_time TIME NOT NULL,
  capacity   INT  NOT NULL DEFAULT 1,
  created_by INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_mock_creator FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT uq_mock_datetime UNIQUE (test_date, start_time),
  CONSTRAINT chk_mock_capacity CHECK (capacity BETWEEN 1 AND 500)
) ENGINE=InnoDB;

CREATE TABLE mock_test_bookings (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  mock_test_id INT NOT NULL,
  user_id      INT NOT NULL,
  status       ENUM('Confirmed','Cancelled') NOT NULL DEFAULT 'Confirmed',
  booked_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  cancelled_at DATETIME NULL,
  -- Helper column: non-NULL only for live bookings, so the UNIQUE key below forbids a
  -- student holding two Confirmed seats in one session, while Cancelled rows stay as history.
  active_user_id INT GENERATED ALWAYS AS (CASE WHEN status = 'Confirmed' THEN user_id END) VIRTUAL,
  CONSTRAINT fk_book_mock FOREIGN KEY (mock_test_id) REFERENCES mock_tests(id) ON DELETE CASCADE,
  CONSTRAINT fk_book_user FOREIGN KEY (user_id)      REFERENCES users(id)      ON DELETE CASCADE,
  CONSTRAINT uq_one_active_booking UNIQUE (mock_test_id, active_user_id),
  INDEX idx_book_user (user_id, status)
) ENGINE=InnoDB;

CREATE TABLE ielts_performance (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  user_id      INT NOT NULL,
  test_date    DATE NOT NULL,
  attempt_type ENUM('Mock','Official') NOT NULL DEFAULT 'Mock',
  listening    DECIMAL(2,1) NOT NULL,
  reading      DECIMAL(2,1) NOT NULL,
  writing      DECIMAL(2,1) NOT NULL,
  speaking     DECIMAL(2,1) NOT NULL,
  overall      DECIMAL(2,1) NOT NULL,
  remarks      VARCHAR(500) NULL,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_perf_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_perf_bands CHECK (
    listening BETWEEN 0 AND 9 AND reading BETWEEN 0 AND 9 AND writing BETWEEN 0 AND 9 AND
    speaking BETWEEN 0 AND 9 AND overall BETWEEN 0 AND 9 AND
    listening*2 = FLOOR(listening*2) AND reading*2 = FLOOR(reading*2) AND
    writing*2 = FLOOR(writing*2) AND speaking*2 = FLOOR(speaking*2) AND overall*2 = FLOOR(overall*2)),
  INDEX idx_perf_user_date (user_id, test_date)
) ENGINE=InnoDB;

CREATE TABLE bookmarks (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NOT NULL,
  resource_id INT NOT NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_bm_user FOREIGN KEY (user_id)     REFERENCES users(id)           ON DELETE CASCADE,
  CONSTRAINT fk_bm_res  FOREIGN KEY (resource_id) REFERENCES study_resources(id) ON DELETE CASCADE,
  CONSTRAINT uq_bookmark UNIQUE (user_id, resource_id)
) ENGINE=InnoDB;

CREATE TABLE user_progress (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NOT NULL,
  resource_id INT NOT NULL,
  activity    ENUM('View','Download','Complete') NOT NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_prog_user FOREIGN KEY (user_id)     REFERENCES users(id)           ON DELETE CASCADE,
  CONSTRAINT fk_prog_res  FOREIGN KEY (resource_id) REFERENCES study_resources(id) ON DELETE CASCADE,
  INDEX idx_prog_user_time (user_id, created_at)
) ENGINE=InnoDB;

CREATE TABLE study_plans (
  id                INT AUTO_INCREMENT PRIMARY KEY,
  user_id           INT NOT NULL,
  target_band       DECIMAL(2,1) NOT NULL,
  daily_study_hours DECIMAL(3,1) NOT NULL,
  start_date        DATE NOT NULL,
  end_date          DATE NOT NULL,
  status            ENUM('Active','Completed','Archived') NOT NULL DEFAULT 'Active',
  created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  -- at most one Active plan per student
  active_user_id INT GENERATED ALWAYS AS (CASE WHEN status = 'Active' THEN user_id END) VIRTUAL,
  CONSTRAINT fk_plan_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT uq_one_active_plan UNIQUE (active_user_id),
  CONSTRAINT chk_plan_dates CHECK (end_date >= start_date)
) ENGINE=InnoDB;

CREATE TABLE plan_tasks (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  plan_id      INT NOT NULL,
  module_id    TINYINT NOT NULL,
  title        VARCHAR(200) NOT NULL,
  description  TEXT NULL,
  due_date     DATE NOT NULL,
  is_done      TINYINT(1) NOT NULL DEFAULT 0,
  completed_at DATETIME NULL,
  CONSTRAINT fk_task_plan   FOREIGN KEY (plan_id)   REFERENCES study_plans(id)   ON DELETE CASCADE,
  CONSTRAINT fk_task_module FOREIGN KEY (module_id) REFERENCES ielts_modules(id),
  INDEX idx_task_plan_due (plan_id, due_date)
) ENGINE=InnoDB;

CREATE TABLE activity_log (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  user_id    INT NULL,
  action     VARCHAR(40)  NOT NULL,
  message    VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_log_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_log_time (created_at),
  INDEX idx_log_user_time (user_id, created_at)
) ENGINE=InnoDB;

CREATE TABLE site_settings (
  setting_key   VARCHAR(50) PRIMARY KEY,
  setting_value VARCHAR(255) NOT NULL
) ENGINE=InnoDB;
INSERT INTO site_settings (setting_key, setting_value) VALUES
  ('site_name','IELTS Odyssey'), ('support_email','support@ieltsodyssey.example'), ('allow_registration','true');

-- JWT deny-list so Logout really invalidates a token before it expires
CREATE TABLE revoked_tokens (
  jti        CHAR(36) PRIMARY KEY,
  expires_at DATETIME NOT NULL,
  INDEX idx_revoked_exp (expires_at)
) ENGINE=InnoDB;
