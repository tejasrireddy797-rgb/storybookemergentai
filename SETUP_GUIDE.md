# Storybook Selling Platform - Setup Guide

## 🚀 Quick Start

### Backend Setup

```bash
# Navigate to backend
cd backend

# Install dependencies
npm install

# Copy environment variables
cp .env.example .env

# Edit .env with your credentials:
# - Stripe API keys
# - Lulu API key
# - Admin email and password
# - JWT secret

# Start development server
npm run dev
```

Backend runs on `http://localhost:5000`

### Frontend Setup

```bash
# Navigate to frontend
cd frontend

# Install dependencies
npm install

# Start development server
npm start
```

Frontend runs on `http://localhost:3000`

---

## 📚 Getting API Keys

### Stripe Setup
1. Go to https://dashboard.stripe.com
2. Create a free account
3. Get your **Secret Key** (starts with `sk_test_`)
4. Get your **Publishable Key** (starts with `pk_test_`)
5. Create a webhook endpoint and get the **Webhook Secret**

### Lulu API Setup
1. Go to https://developer.lulu.com
2. Sign up for a developer account
3. Create an API key
4. Add it to `.env` as `LULU_API_KEY`

### MongoDB Setup (Optional - for persistent data)
1. Go to https://www.mongodb.com/cloud/atlas
2. Create a free cluster
3. Get your connection string
4. Add to `.env` as `MONGODB_URI`

---

## 🔐 Admin Login

**Default Credentials** (change in `.env`):
- Email: `admin@storybook.com`
- Password: `change_this_password`

**Access Admin Panel:**
1. Go to http://localhost:3000/admin/login
2. Enter credentials
3. View dashboard at http://localhost:3000/admin/dashboard

---

## 📱 Features

### For Customers
✅ Browse storybooks
✅ Select quantity
✅ Enter shipping info
✅ Pay with Stripe
✅ Automatic Lulu print order

### For Admins
✅ Login dashboard
✅ View statistics
✅ Manage books
✅ Track orders
✅ Monitor revenue

---

## 🌐 Deployment

### Deploy Backend (Railway/Render/Heroku)

1. **Railway (Recommended - Easiest)**
   ```bash
   # Install Railway CLI
   npm install -g @railway/cli
   
   # Login
   railway login
   
   # Deploy
   railway up
   ```

2. **Render**
   - Push to GitHub
   - Go to https://render.com
   - Connect GitHub repo
   - Deploy

3. **Heroku**
   ```bash
   heroku login
   heroku create your-app-name
   git push heroku main
   ```

### Deploy Frontend (Vercel/Netlify)

1. **Vercel (Recommended for React)**
   - Push to GitHub
   - Go to https://vercel.com
   - Import project
   - Deploy

2. **Netlify**
   - Push to GitHub
   - Go to https://netlify.com
   - Connect GitHub repo
   - Deploy

---

## 🔗 API Endpoints Summary

| Endpoint | Method | Purpose |
|----------|--------|----------|
| `/api/auth/login` | POST | Admin login |
| `/api/books` | GET | Get all books |
| `/api/payments/create-payment-intent` | POST | Create Stripe payment |
| `/api/lulu/create-order` | POST | Send to Lulu for printing |
| `/api/admin/stats` | GET | Admin statistics |
| `/api/admin/orders` | GET | View all orders |

---

## 🐛 Troubleshooting

**Payment not working?**
- Check Stripe API keys in `.env`
- Ensure backend is running
- Check browser console for errors

**Lulu orders not printing?**
- Verify Lulu API key
- Check order details in admin panel
- Contact Lulu support

**Admin login fails?**
- Verify email matches `ADMIN_EMAIL` in `.env`
- Check password
- Clear browser cache

---

## 📞 Support

- **Stripe Docs**: https://stripe.com/docs
- **Lulu API Docs**: https://developer.lulu.com/docs
- **React Docs**: https://react.dev
- **Express Docs**: https://expressjs.com

---

## ✅ Next Steps

1. ✅ Set up backend & frontend locally
2. ✅ Add Stripe & Lulu API keys
3. ✅ Test checkout flow
4. ✅ Deploy backend
5. ✅ Deploy frontend
6. ✅ Go live!

🎉 **Your storybook selling platform is ready!**
