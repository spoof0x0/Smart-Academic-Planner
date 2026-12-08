-- Setup script for Microsoft SQL Server (run the whole file once in SSMS)
IF DB_ID('Communications_Computer_Engineering') IS NULL
    CREATE DATABASE Communications_Computer_Engineering;
GO
USE Communications_Computer_Engineering;
GO

CREATE TABLE Students (
    University_id INT PRIMARY KEY,
    Student_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NULL,
    academic_year INT NOT NULL CHECK (academic_year BETWEEN 1 AND 5),
    Current_gpa DECIMAL(3,2) CHECK (Current_gpa BETWEEN 0 AND 4),
    academic_warnings INT NOT NULL DEFAULT 0
);

CREATE TABLE Courses (
    course_id INT PRIMARY KEY,
    course_code VARCHAR(15) NOT NULL UNIQUE,
    course_name VARCHAR(150) NOT NULL,
    credit_hours INT NOT NULL CHECK (credit_hours > 0),
    academic_level INT NULL CHECK (academic_level BETWEEN 1 AND 5),
    semester INT NULL CHECK (semester BETWEEN 1 AND 3),
    course_type VARCHAR(30) NOT NULL,
    min_credits_required INT NOT NULL DEFAULT 0 CHECK (min_credits_required >= 0)
);

CREATE TABLE Prerequisites (
    course_id INT NOT NULL,
    prerequisite_id INT NOT NULL,
    PRIMARY KEY (course_id, prerequisite_id),
    FOREIGN KEY (course_id) REFERENCES Courses(course_id),
    FOREIGN KEY (prerequisite_id) REFERENCES Courses(course_id)
);

CREATE TABLE Student_Courses (
    student_id INT NOT NULL,
    course_id INT NOT NULL,
    status VARCHAR(10) NOT NULL DEFAULT 'passed' CHECK (status IN ('passed', 'failed', 'improve')),
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES Students(University_id),
    FOREIGN KEY (course_id) REFERENCES Courses(course_id)
);

-- unique only when an email is entered
CREATE UNIQUE INDEX ux_students_email ON Students(email) WHERE email IS NOT NULL;
GO

INSERT INTO Courses (course_id, course_code, course_name, credit_hours, academic_level, semester, course_type, min_credits_required) VALUES
(1, 'BAS010', 'Differential calculus and algebra', 3, 1, 1, 'required', 0),
(2, 'BAS011', 'Physics of Materials & Electricity', 3, 1, 1, 'required', 0),
(3, 'BAS012', 'Engineering Chemistry', 3, 1, 1, 'required', 0),
(4, 'BAS013', 'Statics', 3, 1, 1, 'required', 0),
(5, 'MEC010', 'Engineering Drawing (1)', 2, 1, 1, 'required', 0),
(6, 'BAS014', 'Integral calculus and analytical geometry', 3, 1, 2, 'required', 0),
(7, 'BAS015', 'Physics of Light, Heat and Magnetism', 3, 1, 2, 'required', 0),
(8, 'BAS016', 'Dynamics', 3, 1, 2, 'required', 0),
(9, 'MEC011', 'Engineering Drawing (2)', 2, 1, 2, 'required', 0),
(10, 'MEC012', 'Principles of Manufacturing Engineering', 2, 1, 2, 'required', 0),
(11, 'GEN002', 'Information Technology & Communications', 2, 1, 2, 'required', 0),
(12, 'BAS110', 'Differential equations', 3, 2, 1, 'required', 0),
(13, 'ELE141', 'Principles of Electrical Engineering', 3, 2, 1, 'required', 0),
(14, 'ELE142', 'Elements of Semiconductors', 3, 2, 1, 'required', 0),
(15, 'ELE151', 'Structure Programming', 3, 2, 1, 'required', 0),
(16, 'ELE152', 'Logic Circuits', 3, 2, 1, 'required', 0),
(17, 'GEN101', 'Societal Issues', 1, 2, 1, 'required', 0),
(18, 'BAS111', 'Numerical analysis', 3, 2, 2, 'required', 0),
(19, 'ELE143', 'Electrical Circuits', 3, 2, 2, 'required', 0),
(20, 'ELE144', 'Electronic Circuits (1)', 3, 2, 2, 'required', 0),
(21, 'ELE153', 'Object Oriented Programming', 3, 2, 2, 'required', 0),
(22, 'ELE145', 'Signals and Systems', 3, 2, 2, 'required', 0),
(23, 'ELE251', 'Computer Organization', 3, 3, 1, 'required', 0),
(24, 'ELE241', 'Electronic Circuits (2)', 3, 3, 1, 'required', 0),
(25, 'ELE242', 'Electromagnetic Fields', 3, 3, 1, 'required', 0),
(26, 'ELE252', 'Information Security', 3, 3, 1, 'required', 0),
(27, 'BAS211', 'Complex analysis and transformations', 3, 3, 1, 'required', 0),
(28, 'ELE243', 'Analog Communication Systems', 3, 3, 2, 'required', 0),
(29, 'ELE253', 'Data Structure and Algorithms', 3, 3, 2, 'required', 0),
(30, 'ELE244', 'Digital Signal Processing', 3, 3, 2, 'required', 0),
(31, 'ELE245', 'Electrical Measurements and instrumentation', 3, 3, 2, 'required', 0),
(32, 'BAS210', 'Probability and statistics', 3, 3, 2, 'required', 0),
(33, 'GEN102', 'Professional Ethics', 1, 3, 2, 'required', 0),
(34, 'ELE201', 'Field Training (1)', 1, 3, 3, 'required', 60),
(35, 'ELE352', 'Operating Systems', 3, 4, 1, 'required', 0),
(36, 'ELE353', 'Database Design', 3, 4, 1, 'required', 0),
(37, 'ELE341', 'Digital Communication Systems', 3, 4, 1, 'required', 0),
(38, 'ELE354', 'Artificial Intelligence Systems', 3, 4, 1, 'required', 0),
(39, 'ELE351', 'Embedded Systems and IoT', 2, 4, 2, 'required', 0),
(40, 'ELE342', 'Mobile Communication', 3, 4, 2, 'required', 0),
(41, 'ELE301', 'Field Training (2)', 1, 4, 3, 'required', 90),
(42, 'ELE441', 'Data Communication and Networking', 3, 5, 1, 'required', 0),
(43, 'ELE442', 'Robotic Systems', 3, 5, 1, 'required', 0),
(44, 'ELE401', 'Graduation Project (1)', 2, 5, 1, 'required', 110),
(45, 'ELE443', 'Information Theory and Coding', 3, 5, 2, 'required', 0),
(46, 'ELE444', 'Selected Topics in Communications and Computer Engineering', 3, 5, 2, 'required', 110),
(47, 'ELE445', 'System Analysis and Design', 3, 5, 2, 'required', 0),
(48, 'ELE402', 'Graduation Project (2)', 2, 5, 2, 'required', 0),
(49, 'GEN010', 'English Language', 1, NULL, NULL, 'elective_foreign_lang', 0),
(50, 'GEN020', 'German Language', 1, NULL, NULL, 'elective_foreign_lang', 0),
(51, 'GEN030', 'French Language', 1, NULL, NULL, 'elective_foreign_lang', 0),
(52, 'GEN900', 'Principles of Entrepreneurship and Project Management', 2, NULL, NULL, 'elective_univ', 0),
(53, 'GEN901', 'Communication and Presentation Skills', 2, NULL, NULL, 'elective_univ', 0),
(54, 'GEN902', 'Leadership skills', 2, NULL, NULL, 'elective_univ', 0),
(55, 'GEN903', 'Human Resources Management', 2, NULL, NULL, 'elective_univ', 0),
(56, 'GEN904', 'History of Science, Engineering and Technology', 2, NULL, NULL, 'elective_univ', 0),
(57, 'GEN905', 'Skills Thinking', 2, NULL, NULL, 'elective_univ', 0),
(58, 'GEN906', 'Occupational Psychology', 2, NULL, NULL, 'elective_univ', 0),
(59, 'GEN907', 'Introduction to Economics and Accounting', 2, NULL, NULL, 'elective_univ', 0),
(60, 'ELE343', 'Electromagnetic Waves', 3, NULL, NULL, 'elective_list1', 0),
(61, 'ELE344', 'Antennas and Waves Propagation', 3, NULL, NULL, 'elective_list1', 0),
(62, 'ELE345', 'Satellite Communication Systems', 3, NULL, NULL, 'elective_list1', 0),
(63, 'ELE346', 'Microwave Engineering', 3, NULL, NULL, 'elective_list1', 0),
(64, 'ELE355', 'Computer Architecture', 3, NULL, NULL, 'elective_list1', 0),
(65, 'ELE356', 'Compilers', 3, NULL, NULL, 'elective_list1', 0),
(66, 'ELE357', 'Machine Learning Algorithms', 3, NULL, NULL, 'elective_list1', 0),
(67, 'ELE358', 'Cryptography and Network Security', 3, NULL, NULL, 'elective_list1', 0),
(68, 'ELE480', 'Optical Communication Systems', 2, NULL, NULL, 'elective_list2', 0),
(69, 'ELE481', 'Digital Control Systems', 2, NULL, NULL, 'elective_list2', 0),
(70, 'ELE482', 'Acoustic Engineering', 2, NULL, NULL, 'elective_list2', 0),
(71, 'ELE483', 'Adaptive Signal Processing', 2, NULL, NULL, 'elective_list2', 0),
(72, 'ELE484', 'Advanced Topics in wireless Communication', 2, NULL, NULL, 'elective_list2', 0),
(73, 'ELE485', 'Radar Engineering', 2, NULL, NULL, 'elective_list2', 0),
(74, 'ELE486', 'Modern networks', 2, NULL, NULL, 'elective_list2', 0),
(75, 'ELE487', 'RF Engineering', 2, NULL, NULL, 'elective_list2', 0),
(76, 'ELE488', 'Modeling and Simulations', 2, NULL, NULL, 'elective_list2', 0),
(77, 'ELE489', 'Neural Networks and Deep Learning', 2, NULL, NULL, 'elective_list2', 0),
(78, 'ELE490', 'Computer Graphics', 2, NULL, NULL, 'elective_list2', 0),
(79, 'ELE491', 'Computer Vision', 2, NULL, NULL, 'elective_list2', 0),
(80, 'ELE492', 'Parallel and Distributed Systems', 2, NULL, NULL, 'elective_list2', 0),
(81, 'ELE493', 'Data Mining', 2, NULL, NULL, 'elective_list2', 0),
(82, 'ELE494', 'Mobile Computing', 2, NULL, NULL, 'elective_list2', 0),
(83, 'ELE495', 'Big Data Analysis', 2, NULL, NULL, 'elective_list2', 0),
(84, 'ELE496', 'Web Development', 2, NULL, NULL, 'elective_list2', 0),
(85, 'ELE497', 'Digital Image Processing', 2, NULL, NULL, 'elective_list2', 0),
(86, 'ELE498', 'Microprocessor', 2, NULL, NULL, 'elective_list2', 0),
(87, 'ELE499', 'Digital Systems Design', 2, NULL, NULL, 'elective_list2', 0);

INSERT INTO Prerequisites (course_id, prerequisite_id) VALUES
(6, 1),  -- BAS014 needs BAS010
(7, 2),  -- BAS015 needs BAS011
(9, 5),  -- MEC011 needs MEC010
(12, 6),  -- BAS110 needs BAS014
(13, 2),  -- ELE141 needs BAS011
(14, 2),  -- ELE142 needs BAS011
(15, 11),  -- ELE151 needs GEN002
(16, 11),  -- ELE152 needs GEN002
(18, 12),  -- BAS111 needs BAS110
(19, 13),  -- ELE143 needs ELE141
(20, 13),  -- ELE144 needs ELE141
(20, 14),  -- ELE144 needs ELE142
(21, 15),  -- ELE153 needs ELE151
(22, 12),  -- ELE145 needs BAS110
(23, 16),  -- ELE251 needs ELE152
(24, 20),  -- ELE241 needs ELE144
(25, 13),  -- ELE242 needs ELE141
(26, 12),  -- ELE252 needs BAS110
(27, 12),  -- BAS211 needs BAS110
(28, 22),  -- ELE243 needs ELE145
(29, 21),  -- ELE253 needs ELE153
(30, 22),  -- ELE244 needs ELE145
(31, 13),  -- ELE245 needs ELE141
(31, 14),  -- ELE245 needs ELE142
(32, 12),  -- BAS210 needs BAS110
(35, 29),  -- ELE352 needs ELE253
(35, 23),  -- ELE352 needs ELE251
(36, 21),  -- ELE353 needs ELE153
(37, 28),  -- ELE341 needs ELE243
(38, 29),  -- ELE354 needs ELE253
(39, 24),  -- ELE351 needs ELE241
(40, 37),  -- ELE342 needs ELE341
(40, 22),  -- ELE342 needs ELE145
(41, 34),  -- ELE301 needs ELE201
(42, 37),  -- ELE441 needs ELE341
(43, 24),  -- ELE442 needs ELE241
(43, 39),  -- ELE442 needs ELE351
(45, 37),  -- ELE443 needs ELE341
(47, 36),  -- ELE445 needs ELE353
(48, 44),  -- ELE402 needs ELE401
(60, 25),  -- ELE343 needs ELE242
(61, 25),  -- ELE344 needs ELE242
(62, 37),  -- ELE345 needs ELE341
(63, 25),  -- ELE346 needs ELE242
(64, 23),  -- ELE355 needs ELE251
(65, 35),  -- ELE356 needs ELE352
(66, 38),  -- ELE357 needs ELE354
(67, 26),  -- ELE358 needs ELE252
(68, 37),  -- ELE480 needs ELE341
(69, 22),  -- ELE481 needs ELE145
(69, 27),  -- ELE481 needs BAS211
(70, 24),  -- ELE482 needs ELE241
(71, 30),  -- ELE483 needs ELE244
(72, 40),  -- ELE484 needs ELE342
(73, 25),  -- ELE485 needs ELE242
(74, 42),  -- ELE486 needs ELE441
(75, 63),  -- ELE487 needs ELE346
(76, 22),  -- ELE488 needs ELE145
(77, 38),  -- ELE489 needs ELE354
(78, 29),  -- ELE490 needs ELE253
(79, 38),  -- ELE491 needs ELE354
(80, 64),  -- ELE492 needs ELE355
(81, 38),  -- ELE493 needs ELE354
(82, 21),  -- ELE494 needs ELE153
(82, 40),  -- ELE494 needs ELE342
(83, 38),  -- ELE495 needs ELE354
(84, 36),  -- ELE496 needs ELE353
(85, 30),  -- ELE497 needs ELE244
(86, 23),  -- ELE498 needs ELE251
(87, 16),  -- ELE499 needs ELE152
(87, 24);  -- ELE499 needs ELE241
GO

SELECT COUNT(*) AS courses_count FROM Courses;


SELECT @@SERVERNAME, SERVERPROPERTY('InstanceName');