CREATE DATABASE IF NOT EXISTS markmax_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE markmax_db;

CREATE TABLE IF NOT EXISTS students (
    student_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    student_name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NULL UNIQUE,
    password_hash VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS assignments (
    assignment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    name VARCHAR(255) NOT NULL,
    course VARCHAR(160) NOT NULL,
    deadline DATE NOT NULL,
    weight DECIMAL(8,2) NOT NULL,
    task_type VARCHAR(80) NOT NULL,
    estimated_hours DECIMAL(8,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_assignment_student FOREIGN KEY (student_id)
      REFERENCES students(student_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS task_history (
    history_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course VARCHAR(160) NULL,
    task_type VARCHAR(80) NOT NULL,
    estimated_hours DECIMAL(8,2) NOT NULL,
    actual_hours DECIMAL(8,2) NOT NULL,
    completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_history_student FOREIGN KEY (student_id)
      REFERENCES students(student_id) ON DELETE CASCADE,
    INDEX idx_history_student_type (student_id, task_type)
);

CREATE TABLE IF NOT EXISTS availability (
    availability_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    available_date DATE NOT NULL,
    free_hours DECIMAL(6,2) NOT NULL,
    UNIQUE KEY uq_student_day (student_id, available_date),
    CONSTRAINT fk_availability_student FOREIGN KEY (student_id)
      REFERENCES students(student_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS planning_runs (
    run_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    scheduler_rounds INT NOT NULL DEFAULT 0,
    plan_json LONGTEXT NULL,
    critic_notes TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_run_student FOREIGN KEY (student_id)
      REFERENCES students(student_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS plan_items (
    plan_item_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT NOT NULL,
    assignment_name VARCHAR(255) NOT NULL,
    scheduled_date DATE NOT NULL,
    allocated_hours DECIMAL(8,2) NOT NULL,
    CONSTRAINT fk_plan_run FOREIGN KEY (run_id)
      REFERENCES planning_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS critic_reviews (
    review_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT NOT NULL,
    round_number INT NOT NULL,
    approved BOOLEAN NOT NULL,
    reasons TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_review_run FOREIGN KEY (run_id)
      REFERENCES planning_runs(run_id) ON DELETE CASCADE
);
