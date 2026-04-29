## Event Management System (EMS)

Flask + SQLite reference implementation following your flow rules:
- Admin / Vendor / User login
- Session-based authentication
- Role-based access (Admin only for Maintenance)
- Maintenance → Add Membership + Update Membership (extend/cancel)

### Tech stack
- Python 3.13+
- Flask
- SQLite (local file DB, no external setup)
- Bootstrap UI (basic formatting)

### Quick start (Windows PowerShell)

```bash
.\.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000`.

### Demo accounts
- **Admin**: `admin` / `admin123`
- **Vendor**: `vendor` / `vendor123`
- **User**: `user` / `user123`

### What’s implemented now
- Login/logout + session
- Dashboards by role
- Admin-only Maintenance menu
- Add Membership (all fields required; duration radio default = 6 months)
- Update Membership (membership number required; auto-populate; extend default = 6 months; cancel supported)

### Data model (simplified for project)
- **users**: username, password_hash, role
- **memberships**: membership_no, vendor_name, vendor_email, category, start_date, end_date, status

