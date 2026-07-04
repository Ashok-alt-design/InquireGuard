# InquireGuard — AI-Solutions Web System
**Student Name:** Ashok Rawal  
**Student ID:** 250909348  
**Module:** CET333 — Product Development  
**Programme:** BSc (Hons) Computer Systems Engineering  

---

## About
InquireGuard is a web-based inquiry management system built for AI-Solutions, a fictitious AI startup based in Sunderland. The system allows potential customers to submit inquiries via a Contact Us form and provides a secure password-protected admin area to manage those inquiries.

---

## Requirements
- Python 3.12
- XAMPP (Apache + MySQL)
- pip packages (see below)

---

## Installation

### 1. Install XAMPP
Download and install XAMPP from https://www.apachefriends.org  
Start **Apache** and **MySQL** from the XAMPP Control Panel.

### 2. Set Up the Database
1. Open **phpMyAdmin** at `http://localhost/phpmyadmin`
2. Create a new database called `inquireguard`
3. Run the following SQL to create all required tables:

```sql
CREATE TABLE `users` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(100) NOT NULL,
  `email` varchar(200) NOT NULL,
  `password` varchar(255) NOT NULL,
  `password_history` text DEFAULT NULL,
  `totp_secret` varchar(100) DEFAULT NULL,
  `totp_enabled` tinyint(1) DEFAULT 0,
  `email_verified` tinyint(1) DEFAULT 0,
  `login_attempts` int(11) DEFAULT 0,
  `locked_until` datetime DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `pending_registrations` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(100) NOT NULL,
  `email` varchar(200) NOT NULL,
  `password` varchar(255) NOT NULL,
  `verify_token` varchar(255) NOT NULL,
  `expires_at` datetime NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `password_reset_tokens` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `user_id` int(11) NOT NULL,
  `token` varchar(255) NOT NULL,
  `expires_at` datetime NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `trusted_devices` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `user_id` int(11) NOT NULL,
  `device_token` varchar(255) NOT NULL,
  `device_name` varchar(255) DEFAULT NULL,
  `expires_at` datetime NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `device_verify_tokens` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `user_id` int(11) NOT NULL,
  `token` varchar(255) NOT NULL,
  `expires_at` datetime NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `inquiries` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `full_name` varchar(200) NOT NULL,
  `email` varchar(200) NOT NULL,
  `phone` varchar(50) NOT NULL,
  `company` varchar(200) NOT NULL,
  `country` varchar(100) NOT NULL,
  `job_title` varchar(200) NOT NULL,
  `inquiry_type` varchar(100) NOT NULL,
  `message` text NOT NULL,
  `status` enum('Unread','Read','Resolved') DEFAULT 'Unread',
  `submitted_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `feedback` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `full_name` varchar(200) NOT NULL,
  `company` varchar(200) NOT NULL,
  `rating` int(11) NOT NULL,
  `message` text NOT NULL,
  `status` enum('Pending','Approved','Rejected') DEFAULT 'Pending',
  `submitted_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `articles` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `content` text NOT NULL,
  `author` varchar(100) NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `gallery` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `image_data` longblob NOT NULL,
  `image_type` varchar(50) NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `events` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `description` text NOT NULL,
  `event_date` date NOT NULL,
  `location` varchar(200) NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 3. Install Python Packages
Open a terminal in the project folder and run:

```
pip install flask flask-mysqldb flask-mail flask-limiter bcrypt pyotp qrcode requests google-generativeai
```

### 4. Run the Application
```
python app.py
```

Then open your browser and go to:  
`http://localhost:5000`

---

## Project Structure
```
INQUIREGUARD/
├── app.py
├── static/
│   └── style.css
└── templates/
    ├── landing.html
    ├── inquiry.html
    ├── articles.html
    ├── view_article.html
    ├── gallery.html
    ├── events.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── view_inquiry.html
    ├── admin_feedback.html
    ├── admin_articles.html
    ├── add_article.html
    ├── admin_gallery.html
    ├── add_gallery_photo.html
    ├── admin_events.html
    ├── add_event.html
    ├── manage_admins.html
    ├── forgot_password.html
    ├── reset_password.html
    ├── setup_totp.html
    ├── verify_totp.html
    ├── verify_device.html
    ├── check_email.html
    ├── device_expired.html
    └── email_expired.html
```

---

## Admin Access
- URL: `http://localhost:5000/login`
- Only registered admin accounts can log in
- Login requires password + TOTP (Google Authenticator)

---

## Key Features
- Customer Contact Us form (no login required)
- Password-protected admin dashboard
- AI-powered inquiry categorisation (Gemini AI)
- Photo gallery of promotional events
- Upcoming and past events section
- Articles section
- Customer feedback with ratings
- Multi-Factor Authentication (TOTP)
- Rate limiting and account lockout
- Email verification and password reset
