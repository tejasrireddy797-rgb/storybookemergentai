# 🏪 Storieswewrote - Admin Setup & Security Guide

## Admin Login Credentials

### Default Credentials
```
Email: admin@storybook.com
Password: your_secure_password_here
```

### Access Admin Panel
**Local:** `http://localhost:3000/admin/login`
**Production:** `https://storieswewrote.com/admin/login`

### Change These Immediately!

1. Update in `backend/.env`:
```bash
ADMIN_EMAIL=your-email@gmail.com
ADMIN_PASSWORD=your-new-secure-password
```

2. Redeploy backend

---

## Admin Dashboard Features

### 📊 Statistics
- Total Orders
- Total Revenue
- Total Books
- Pending Orders

### 📦 Order Management
- View all orders
- Update order status
- Track payments
- Monitor Lulu printing status

### 📚 Book Management
- Add new books
- Set prices
- Edit descriptions
- Delete books
- Manage inventory

---

## 🔒 Security Best Practices

### Passwords
- Use strong, unique password
- Change every 90 days
- Never share credentials
- Use different passwords for other services

### API Keys
- Store only in `.env` (never in code)
- Rotate keys regularly
- Use separate keys for test/production
- Monitor Stripe for unauthorized access

### Access Control
- Only share admin URL with trusted people
- Use VPN for remote access (optional)
- Monitor login attempts
- Log out after each session

---

## 🔄 Session Management

### JWT Token
- Expires in: 7 days (configured in `.env`)
- Stored in: Browser localStorage
- Auto-logout on expiration
- Secure HTTP-only cookies (recommended for production)

### Logout
- Click logout button (destroys token)
- Clear browser cache for safety
- Token cannot be reused after logout

---

## 👥 Multi-User Admin (Future)

When ready to add multiple admins:

```javascript
// Connect to MongoDB
const adminSchema = new Schema({
  email: String,
  password: String,  // bcrypt hashed
  role: String,      // 'admin', 'editor', 'viewer'
  createdAt: Date
});
```

---

## 🚨 Emergency Procedures

### Compromised Password
1. Change `ADMIN_PASSWORD` in `.env`
2. Redeploy backend
3. All existing tokens become invalid
4. Re-login with new password

### Lost Access
1. Access backend server directly
2. Reset password in `.env`
3. Redeploy
4. Login again

### Suspicious Activity
1. Check Stripe dashboard for unauthorized charges
2. Review backend logs for failed login attempts
3. Change admin credentials immediately
4. Contact Stripe support if needed

---

## 🔍 Monitoring

### Check Backend Logs
```bash
# Railway
railway logs

# Or Render dashboard:
# Settings → Logs
```

### Monitor Stripe
1. Go to: https://dashboard.stripe.com
2. Check recent transactions
3. Monitor webhook deliveries
4. Set up Stripe alerts

### Check Orders Daily
1. Log into: https://storieswewrote.com/admin/login
2. View dashboard statistics
3. Check pending orders
4. Update statuses

---

## ✅ Admin Checklist

- [ ] Changed default password
- [ ] Set strong JWT secret
- [ ] Bookmarked admin login page
- [ ] Tested admin login
- [ ] Verified orders display
- [ ] Monitor first few transactions
- [ ] Check Stripe dashboard daily
- [ ] Keep backups of important data

---

## 📧 Email Notifications (Optional)

To add email alerts for new orders:

```javascript
// In backend/routes/orders.js
const nodemailer = require('nodemailer');

const transporter = nodemailer.createTransport({
  service: 'gmail',
  auth: {
    user: process.env.EMAIL_USER,
    pass: process.env.EMAIL_PASSWORD
  }
});

// Send email when order created
await transporter.sendMail({
  from: process.env.EMAIL_USER,
  to: process.env.ADMIN_EMAIL,
  subject: `New Order from Storieswewrote!`,
  html: `<p>New order received!</p>`
});
```

---

## 📅 Daily Admin Tasks

1. **Morning**: Check orders overnight
2. **Throughout day**: Monitor Stripe for payments
3. **Update orders**: Change status as books print
4. **Review analytics**: Check dashboard stats
5. **End of day**: Export daily report (if needed)

---

## 📊 Key Metrics to Track

- **Daily Orders**: How many books ordered
- **Daily Revenue**: Total payment received
- **Pending Orders**: Books waiting to print
- **Customer Satisfaction**: Track repeat buyers
- **Print Status**: Monitor Lulu printing times

---

## 📞 Support Resources

- **Stripe Issues**: https://support.stripe.com
- **Lulu Issues**: https://support.lulu.com
- **Backend Issues**: Check server logs
- **Payment Issues**: Contact Stripe support

---

## 🎯 Growth Tips

1. **Monitor customer feedback** in orders
2. **Track popular books** via dashboard stats
3. **Optimize pricing** based on sales
4. **Add new books** regularly
5. **Promote best sellers** on your website

---

**Your Storieswewrote admin panel is secure and ready to manage your business!** 🚀
