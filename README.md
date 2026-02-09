# Home Services Platform

A comprehensive web-based platform for connecting service providers and customers for home services. Built with Flask, PostgreSQL, and features advanced customer analytics and retention analysis.

## 📋 Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Database Setup](#database-setup)
- [Usage Guide](#usage-guide)
- [Analytics System](#analytics-system)
- [API Endpoints](#api-endpoints)
- [File Descriptions](#file-descriptions)
- [Troubleshooting](#troubleshooting)
- [Future Enhancements](#future-enhancements)

---

## ✨ Features

### Core Features
- **User Authentication** - Secure login/signup with email verification
- **User Roles** - Support for customers and service providers
- **Service Management** - Create, edit, and manage services
- **Booking System** - Book services with status tracking
- **Rating & Reviews** - Rate and review completed services
- **Portfolio Management** - Service providers can showcase their work
- **Favorites** - Customers can save favorite services
- **Notifications** - Real-time notifications for bookings and messages
- **Password Reset** - Secure password reset via email

### Advanced Features
- **Customer Segmentation** - Automatic customer categorization (6 segments)
- **Retention Analysis** - Cohort analysis and churn prediction
- **CLV Analysis** - Customer Lifetime Value tracking
- **Engagement Scoring** - 0-100 engagement score calculation
- **AI Recommendations** - Smart campaign and action suggestions
- **Campaign Management** - 6 automated campaign types
- **Analytics Dashboard** - Real-time analytics with 5 analysis tabs
- **REST API** - 25+ API endpoints for analytics
- **Data Export** - CSV and JSON export capabilities

---

## 🛠 Tech Stack

### Backend
- **Framework**: Flask 2.0+
- **ORM**: SQLAlchemy
- **Database**: PostgreSQL
- **Authentication**: Flask-Login
- **Email**: Flask-Mail
- **Form Validation**: Flask-WTF

### Frontend
- **Template Engine**: Jinja2
- **CSS Framework**: Bootstrap 5
- **Charting**: Chart.js 3.9.1
- **Icons**: Bootstrap Icons

### Additional Libraries
- **Werkzeug** - Security and utilities
- **python-dotenv** - Environment configuration
- **Pillow** - Image processing
- **itsdangerous** - URL-safe tokens
- **email-validator** - Email validation

---

## 📁 Project Structure

```
home_services_app/
├── app.py                          # Main Flask application
├── analytics.py                    # Customer analytics engine
├── analytics_routes.py             # Analytics API endpoints
├── campaign_manager.py             # Campaign automation system
├── requirements.txt                # Python dependencies
├── .env                           # Environment variables (create from .env.example)
├── .env.example                   # Environment template
├── .gitignore                     # Git ignore rules
│
├── templates/                      # HTML templates
│   ├── base.html                  # Base template
│   ├── index.html                 # Homepage
│   ├── login.html                 # Login page
│   ├── signup.html                # Sign up page
│   ├── user_dashboard.html        # Customer dashboard
│   ├── provider_dashboard.html     # Provider dashboard
│   ├── provider_profile.html       # Provider profile
│   ├── edit_profile.html           # Profile editing
│   ├── add_service.html            # Add service form
│   ├── book_service.html           # Booking page
│   ├── upload_portfolio.html       # Portfolio upload
│   ├── analytics_dashboard.html    # Analytics dashboard
│   ├── favorites.html              # Favorites page
│   ├── notifications.html          # Notifications page
│   ├── forgot_password.html        # Forgot password
│   └── reset_password.html         # Reset password
│
├── static/                         # Static files
│   └── uploads/                   # User uploads
│       ├── portfolio/             # Portfolio images
│       ├── problems/              # Problem photos
│       └── works/                 # Work photos
│
└── __pycache__/                    # Python cache (auto-generated)
```

---

## 📦 Installation

### Prerequisites
- Python 3.8+
- PostgreSQL 12+
- Git (optional)

### Step 1: Clone Repository
```bash
git clone <repository-url>
cd home_services_app
```

### Step 2: Create Virtual Environment
```bash
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment
```bash
# Copy environment template
cp .env.example .env

# Edit .env with your configuration
# See Configuration section below
```

---

## ⚙️ Configuration

### Environment Variables (.env)

```env
# Flask Configuration
SECRET_KEY=your-secret-key-here-change-in-production

# Google Maps API (optional)
GOOGLE_MAPS_API_KEY=your-google-maps-api-key

# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/home_services

# Email Configuration (for password reset, notifications)
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-specific-password

# Application Settings
FLASK_ENV=development
DEBUG=True
```

### Google Maps Configuration

**Required for** location-based booking features (optional)

#### Step 1: Get API Key
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable these APIs:
   - Maps JavaScript API
   - Places API
4. Create an API key (Restrict to HTTP referrer: `localhost:5000`)

#### Step 2: Add to .env
```env
GOOGLE_MAPS_API_KEY=your-api-key-here
```

#### Step 3: Verify
- Open booking page: http://localhost:5000/book_service
- Check browser console (F12) for any errors
- If no errors, map should load when booking modal opens

### Database Configuration

**Default Database**: PostgreSQL

```
URI: postgresql://postgres:password@localhost:5432/home_services
Host: localhost
Port: 5432
Database: home_services
Username: postgres
```

**Alternative Databases**: The app supports SQLite and MySQL via SQLAlchemy abstraction.

---

## 🚀 Running the Application

### Development Mode

```bash
# Navigate to project directory
cd home_services_app

# Activate virtual environment (if not already active)
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate

# Run the application
python app.py
```

**Output:**
```
* Running on http://127.0.0.1:5000
* Debug mode: on
```

### Access the Application

Open your browser and navigate to:
- **Homepage**: http://localhost:5000
- **Sign Up**: http://localhost:5000/signup
- **Login**: http://localhost:5000/login
- **Analytics Dashboard**: http://localhost:5000/analytics-dashboard

---

## 🗄️ Database Setup

### Create Database

```sql
-- Connect to PostgreSQL
psql -U postgres

-- Create database
CREATE DATABASE home_services;

-- Connect to the new database
\c home_services
```

### Initialize Database Tables

The application automatically creates tables on first run via SQLAlchemy.

To manually initialize (if needed):
```bash
python
>>> from app import app, db
>>> with app.app_context():
...     db.create_all()
>>> exit()
```

### Database Tables

The application uses the following tables:

- **user** - User accounts (customers and providers)
- **service_category** - Service categories
- **service** - Services offered
- **service_package** - Service packages/pricing
- **booking** - Service bookings
- **review** - Service reviews and ratings
- **favorite** - Favorite services
- **portfolio** - Service provider portfolios
- **rating** - Customer ratings
- **provider_work** - Provider's completed work
- **notification** - User notifications
- **email_verification_token** - Email verification tokens
- **password_reset_token** - Password reset tokens

---

## 📖 Usage Guide

### For Customers

#### 1. Create Account
- Click **Sign Up**
- Enter email, username, password
- Verify email address
- Complete profile information

#### 2. Browse Services
- Visit homepage
- Filter by category or location
- Search for specific services
- View provider profiles and ratings

#### 3. Book Services
- Click **Book Service**
- Select date and time
- Confirm booking
- Receive confirmation notification

#### 4. Review & Rate
- After service completion
- Click **Rate Service**
- Provide star rating (1-5)
- Write detailed review

#### 5. View Analytics
- Login as admin/provider
- Click **Analytics** button
- Explore customer insights

#### 6. Manage Favorites
- Click heart icon on services
- Access all favorites in **Favorites** section
- Quickly rebook favorite services

### For Service Providers

#### 1. Create Provider Account
- Sign up as provider
- Complete profile with credentials
- Verify email address

#### 2. Add Services
- Go to **Provider Dashboard**
- Click **Add New Service**
- Enter service details:
  - Name
  - Description
  - Category
  - Price
  - Duration

#### 3. Build Portfolio
- Click **Build Portfolio**
- Upload images of completed work
- Add titles and descriptions
- Showcase expertise

#### 4. Manage Bookings
- View assigned bookings in dashboard
- Accept/Reject bookings
- Update booking status
- Receive notifications

#### 5. Access Analytics
- Click **Analytics** button (green button in dashboard)
- View customer segmentation
- Analyze retention metrics
- See recommendations
- Export reports

---

## 📊 Analytics System

### Overview

The platform includes a comprehensive analytics system for understanding customer behavior and retention.

### Key Components

#### 1. Customer Segmentation
Customers automatically categorized into 6 segments:

- **NEW** (🆕) - Created in last 30 days
- **ACTIVE** (💪) - Booked in last 30 days
- **LOYAL** (⭐) - 3+ bookings in 90 days
- **VIP** (👑) - 5+ bookings + 4.5+ avg rating
- **AT_RISK** (⚠️) - No bookings for 60+ days
- **INACTIVE** (❌) - No recent activity

#### 2. Retention Metrics
- Cohort retention analysis
- Weekly retention rates
- Churn identification
- At-risk customer detection

#### 3. CLV Analysis
- Customer Lifetime Value calculation
- Value distribution
- Top customers ranking
- Spending patterns

#### 4. Engagement Scoring
0-100 scale based on:
- Booking frequency (30 points)
- Review participation (20 points)
- Favorites usage (20 points)
- Rating quality (15 points)
- Account completeness (15 points)

#### 5. AI Recommendations
Automatic action suggestions:
- Win-back campaigns
- VIP loyalty programs
- Re-engagement campaigns
- Onboarding sequences
- Upsell opportunities
- Feedback requests

### Accessing Analytics Dashboard

**URL**: http://localhost:5000/analytics-dashboard

**Tabs**:
1. **Segmentation** - Customer distribution
2. **Retention & Churn** - Retention analysis
3. **Customer Value** - CLV metrics
4. **Engagement** - Engagement scores
5. **Actions** - Recommendations

### Export Data

- **CSV Format** - Download segment/CLV/churn data
- **JSON Format** - Complete analytics report

---

## 🔌 API Endpoints

### Analytics Endpoints

#### Customer Segmentation
```
GET /api/analytics/segments
GET /api/analytics/segment/<user_id>
GET /api/analytics/segments/summary
```

#### Churn Analysis
```
GET /api/analytics/churn-risk
GET /api/analytics/churn-risk/<user_id>
```

#### CLV Analysis
```
GET /api/analytics/clv
GET /api/analytics/clv/top-customers
```

#### Engagement
```
GET /api/analytics/engagement
GET /api/analytics/engagement/<user_id>
```

#### Recommendations
```
GET /api/analytics/recommendations
GET /api/analytics/recommendations/<user_id>
```

#### Dashboard & Export
```
GET /api/analytics/dashboard
GET /api/analytics/export/csv
POST /api/analytics/search
```

### Response Format

All endpoints return JSON:

```json
{
  "status": "success",
  "data": { ... },
  "timestamp": "2026-01-29T12:00:00"
}
```

---

## 📄 File Descriptions

### Core Application Files

#### `app.py` (817 lines)
Main Flask application file containing:
- Database models (User, Booking, Service, Review, etc.)
- Authentication routes (login, signup, logout)
- Service management routes
- Booking system
- Portfolio management
- Email verification
- Error handling
- Blueprint registration for analytics

#### `analytics.py` (550+ lines)
Customer analytics engine with:
- `CustomerSegment` enum (6 segment types)
- `CustomerAnalytics` class with 8 static methods:
  - `get_customer_segment()` - Segment classification
  - `segment_all_customers()` - Full segmentation
  - `get_retention_metrics()` - Cohort analysis
  - `get_churn_risk_customers()` - At-risk identification
  - `get_lifetime_value_analysis()` - CLV calculation
  - `get_engagement_score()` - Engagement scoring
  - `get_recommendations()` - AI recommendations
  - `export_analytics_report()` - Complete report

#### `analytics_routes.py` (438 lines)
Flask blueprint with 25+ API endpoints for:
- Customer segmentation queries
- Churn risk analysis
- Retention metrics
- CLV queries
- Engagement scoring
- Recommendation generation
- Dashboard data
- Export functionality
- Search and filtering

#### `campaign_manager.py` (400+ lines)
Campaign automation system with:
- `CampaignType` enum (6 campaign types)
- `Campaign` class for campaign data
- `CampaignManager` with campaign creation methods:
  - Win-back campaigns
  - VIP loyalty programs
  - Re-engagement campaigns
  - Onboarding sequences
  - Upsell opportunities
  - Feedback requests
- Email template generation (6 templates)

### Template Files

#### `base.html`
Base template with:
- Navigation bar
- User authentication links
- Flash message display
- Footer

#### `provider_dashboard.html`
Provider dashboard featuring:
- Profile completion card
- Services list
- Portfolio display
- Assigned bookings
- **Analytics button** for dashboard access

#### `user_dashboard.html`
Customer dashboard with:
- Booking history
- Service recommendations
- Recent reviews
- Favorite services

#### `analytics_dashboard.html` (600+ lines)
Interactive analytics dashboard with:
- 5 main tabs (Segmentation, Retention, CLV, Engagement, Actions)
- Real-time metrics display
- Chart.js visualizations
- Interactive data tables
- CSV/JSON export buttons
- Responsive design

#### Other Templates
- `login.html` - User login
- `signup.html` - User registration
- `add_service.html` - Service creation
- `book_service.html` - Booking interface
- `edit_profile.html` - Profile management
- `upload_portfolio.html` - Portfolio management
- `notifications.html` - User notifications
- `favorites.html` - Favorite services
- `forgot_password.html` - Password reset request
- `reset_password.html` - Password reset form

---

## 🐛 Troubleshooting

### Database Connection Error
```
Error: could not translate host name to address
```
**Solution**: Check DATABASE_URL in .env file - ensure host and credentials are correct.

### Import Error: Circular Import
```
Error: cannot import name 'analytics_bp' from partially initialized module
```
**Solution**: This is fixed in the current version. Imports are done inside functions to avoid circular dependencies.

### Port Already in Use
```
Error: Address already in use
```
**Solution**: 
```bash
# Find and kill process on port 5000
# Windows:
netstat -ano | findstr :5000
taskkill /PID <PID> /F

# macOS/Linux:
lsof -ti:5000 | xargs kill -9
```

### Database Doesn't Exist
```
Error: database "home_services" does not exist
```
**Solution**: Create the database in PostgreSQL:
```sql
CREATE DATABASE home_services;
```

### Email Not Sending
Ensure email configuration in .env:
- Use Gmail app-specific password (not regular password)
- Enable "Less secure app access" if using regular password
- Check SMTP settings are correct

### Static Files Not Loading
Ensure `static/` and `static/uploads/` directories exist:
```bash
mkdir -p static/uploads/portfolio
mkdir -p static/uploads/problems
mkdir -p static/uploads/works
```

### Google Maps Not Loading
**Error**: "Google Maps API key not configured"

**Solutions**:
1. **Check .env file**:
   - Verify `GOOGLE_MAPS_API_KEY` is set
   - Restart the Flask app after changes

2. **Check API Key**:
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Verify API key is valid
   - Ensure Maps JavaScript API and Places API are enabled

3. **Check Restrictions**:
   - API key should allow `localhost:5000`
   - For production, add your domain

4. **Browser Console** (F12):
   - Check for JavaScript errors
   - Look for "Google Maps API" errors
   - Check network tab for API requests

5. **Without API Key**:
   - Map feature is optional
   - Booking still works with manual address entry
   - Just leave `GOOGLE_MAPS_API_KEY` blank in .env

---

## 🚀 Future Enhancements

### Planned Features
- [ ] Payment integration (Stripe/PayPal)
- [ ] Mobile app (React Native)
- [ ] Video consultations
- [ ] Advanced scheduling system
- [ ] Real-time chat
- [ ] SMS notifications
- [ ] Multi-language support
- [ ] Dark mode
- [ ] Advanced reporting
- [ ] Machine learning churn prediction
- [ ] RFM analysis
- [ ] Price optimization
- [ ] Customer journey mapping
- [ ] Webhook integrations
- [ ] API rate limiting

### Performance Improvements
- [ ] Database caching layer (Redis)
- [ ] Query optimization
- [ ] Async task processing (Celery)
- [ ] CDN integration
- [ ] Image optimization
- [ ] Database indexing strategy

### Security Enhancements
- [ ] Two-factor authentication (2FA)
- [ ] CSRF protection enhancement
- [ ] Rate limiting
- [ ] API key authentication
- [ ] Audit logging
- [ ] Data encryption at rest
- [ ] HTTPS enforcement

---

## 📞 Support & Documentation

### Getting Help

1. **Check Troubleshooting** - See Troubleshooting section
2. **Review Code Comments** - Well-commented code
3. **Check API Docs** - Full endpoint documentation
4. **Email Configuration** - Guide in .env.example

### Additional Resources

- [Flask Documentation](https://flask.palletsprojects.com/)
- [SQLAlchemy Docs](https://docs.sqlalchemy.org/)
- [PostgreSQL Docs](https://www.postgresql.org/docs/)
- [Bootstrap Documentation](https://getbootstrap.com/docs/)
- [Chart.js Documentation](https://www.chartjs.org/docs/)

---

## 📝 License

This project is proprietary. All rights reserved.

---

## 👥 Contributing

For contributions, please:
1. Create a feature branch
2. Make your changes
3. Test thoroughly
4. Submit pull request

---

## 🎉 Quick Start Checklist

- [ ] Python 3.8+ installed
- [ ] PostgreSQL installed and running
- [ ] Repository cloned
- [ ] Virtual environment created and activated
- [ ] Dependencies installed: `pip install -r requirements.txt`
- [ ] .env file created and configured
- [ ] Database created in PostgreSQL
- [ ] Application running: `python app.py`
- [ ] Accessed at: http://localhost:5000

---

## 📊 Application Statistics

- **Total Lines of Code**: 2000+
- **Number of Routes**: 50+
- **Database Tables**: 13
- **API Endpoints**: 25+
- **HTML Templates**: 16
- **Key Features**: 15+

---

**Created**: January 29, 2026
**Last Updated**: January 29, 2026
**Status**: Production Ready ✅

---

For questions or issues, please refer to the troubleshooting section or review the inline code documentation.
