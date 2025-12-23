# User Authentication System

## Overview

The D-MRV System now features a complete user registration and authentication system with role-based access control.

## Features

✅ **User Registration** - Create new accounts with username, email, and password
✅ **Secure Authentication** - Bcrypt password hashing
✅ **Role-Based Access** - Three roles: NGO, Validator, Admin
✅ **JWT Tokens** - Secure session management
✅ **Database Storage** - All user data stored in SQLite

## Getting Started

### 1. Sign Up

Navigate to: **http://localhost:8000/static/signup.html**

**Registration Requirements:**
- **Username**: Minimum 3 characters, must be unique
- **Email**: Valid email address, must be unique
- **Password**: Minimum 6 characters
- **Role**: Choose from:
  - 🏢 **NGO / Restoration Project** - Submit proof of restoration activities
  - ✅ **Validator** - Review and approve submissions
  - 👑 **Administrator** - Full system access and user management
- **Organization**: Optional field for your organization name

### 2. Log In

Navigate to: **http://localhost:8000/** (or `/static/login.html`)

Enter your username and password. The system will automatically:
- Verify your credentials
- Extract your role from the database
- Redirect you to the appropriate portal:
  - NGO → NGO Portal
  - Validator → Validator Portal
  - Admin → Admin Dashboard

## Database Schema

### Users Table

```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    organization TEXT,
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
)
```

## API Endpoints

### POST `/register`
Register a new user account.

**Request Body:**
```json
{
  "username": "john_doe",
  "email": "john@example.com",
  "password": "secure123",
  "role": "ngo",
  "organization": "Green Earth NGO"
}
```

**Response:**
```json
{
  "id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "role": "ngo",
  "organization": "Green Earth NGO",
  "created_at": "2025-10-29T12:00:00Z",
  "is_active": true
}
```

**Errors:**
- `400` - Validation error (username too short, password too weak, invalid role)
- `400` - Username or email already exists

### POST `/token`
Login and obtain JWT access token.

**Request (Form Data):**
```
username=john_doe&password=secure123
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**Errors:**
- `401` - Incorrect username or password
- `401` - Account is deactivated

## Security Features

### Password Hashing
- Uses **bcrypt** algorithm
- Passwords are never stored in plain text
- Automatic salt generation

### JWT Tokens
- Contains username and role
- Signed with secret key (HS256)
- Must be included in Authorization header for protected endpoints

### Role-Based Access Control
- Endpoints check user role before granting access
- Validators can only approve/reject submissions
- Admins have full system access
- NGOs can only submit and view their own data

## Example Workflow

### Complete Registration and Submission Flow

1. **Register as NGO:**
   ```bash
   curl -X POST http://localhost:8000/register \
     -H "Content-Type: application/json" \
     -d '{
       "username": "green_earth",
       "email": "contact@greenearth.org",
       "password": "secure123",
       "role": "ngo",
       "organization": "Green Earth Initiative"
     }'
   ```

2. **Login:**
   ```bash
   curl -X POST http://localhost:8000/token \
     -H "Content-Type: application/x-www-form-urlencoded" \
     -d "username=green_earth&password=secure123"
   ```

3. **Use Token for Authenticated Requests:**
   ```bash
   curl -X POST http://localhost:8000/submit-proof-async \
     -H "Authorization: Bearer YOUR_TOKEN_HERE" \
     -F "farmer_id=FARMER001" \
     -F "file=@video.mp4"
   ```

## User Management Functions

Located in `database/db.py`:

- `create_user()` - Create new user with hashed password
- `get_user_by_username()` - Retrieve user by username
- `get_user_by_email()` - Retrieve user by email
- `update_user_password()` - Update user password
- `deactivate_user()` - Deactivate user account
- `get_all_users()` - List all users (optionally filtered by role)

## Password Reset (Future Enhancement)

Currently not implemented. Future versions will include:
- Forgot password functionality
- Email verification
- Password reset tokens
- Account recovery

## Production Considerations

Before deploying to production:

1. **Change SECRET_KEY** in `validators/auth_real.py`
   ```python
   SECRET_KEY = os.environ.get('SECRET_KEY', 'your-production-secret-key')
   ```

2. **Add Email Verification**
   - Send verification emails on registration
   - Require email confirmation before activation

3. **Implement Rate Limiting**
   - Prevent brute force attacks on login
   - Limit registration attempts

4. **Add Password Requirements**
   - Minimum complexity rules
   - Password expiration policies

5. **Enable HTTPS**
   - Never transmit credentials over HTTP in production

6. **Add Account Lockout**
   - Temporary lockout after failed login attempts

7. **Audit Logging**
   - Log all authentication events
   - Track login/logout activity

## Troubleshooting

**Issue: "Incorrect username or password" on login**
- Verify username exists in database
- Ensure password is correct (case-sensitive)
- Check that account is active (`is_active = 1`)

**Issue: "Username already exists" on registration**
- Choose a different username
- Check database for existing users

**Issue: "Invalid role" on registration**
- Role must be exactly: `ngo`, `validator`, or `admin`
- Case-sensitive

**Issue: Token not working for authenticated requests**
- Include token in Authorization header: `Bearer YOUR_TOKEN`
- Verify token hasn't expired
- Check that user still exists and is active

## Testing

Test the authentication system with these steps:

1. Open browser to `http://localhost:8000/static/signup.html`
2. Register a new NGO user
3. Navigate to `http://localhost:8000/`
4. Login with your new credentials
5. Verify redirect to NGO portal
6. Submit a proof to test authenticated submission

Repeat for validator and admin roles to test complete workflow!
