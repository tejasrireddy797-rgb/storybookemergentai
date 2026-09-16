# 🚀 Quick Start - 5 Minute Setup

## Storieswewrote Platform

---

## Prerequisites
- Node.js 18+ installed
- Git installed
- Stripe account created
- GitHub account

---

## 1️⃣ Clone & Setup (2 min)

```bash
# Clone repo
git clone https://github.com/tejasrireddy797-rgb/storybookemergentai.git
cd storybookemergentai

# Backend setup
cd backend
npm install
cp .env.example .env

# Add your Stripe keys to .env
# STRIPE_SECRET_KEY=sk_test_51UG5...
# STRIPE_PUBLIC_KEY=pk_test_51UG5...
# STRIPE_WEBHOOK_SECRET=whsec_wRNf...
```

---

## 2️⃣ Start Backend (1 min)

```bash
npm run dev

# You should see:
# Backend server running on port 5000
# ✅ Ready for requests
```

---

## 3️⃣ Start Frontend (1 min)

```bash
# New terminal
cd frontend
npm install
npm start

# Opens automatically at http://localhost:3000
```

---

## 4️⃣ Test Login (1 min)

1. Go to: `http://localhost:3000/admin/login`
2. Email: `admin@storybook.com`
3. Password: (check your .env ADMIN_PASSWORD)
4. Click Login
5. See dashboard! ✅

---

## 5️⃣ Test Checkout (Optional)

1. Go to: `http://localhost:3000/`
2. Select a book
3. Enter test info
4. Click "Proceed to Payment"
5. Use test card: `4242 4242 4242 4242`

---

## ✅ You're Ready!

**Local development:** http://localhost:3000
**Backend API:** http://localhost:5000
**Admin:** http://localhost:3000/admin/login

---

## 🚀 Production Setup

When ready to go live with **storieswewrote.com**:

1. Buy domain: `storieswewrote.com` (~$10/year)
2. Deploy backend to Railway (free starter)
3. Deploy frontend to Vercel (free)
4. Connect domain (DNS setup)
5. Enable live Stripe payments
6. **LIVE:** https://storieswewrote.com ✅

**Full guide:** See [PRODUCTION_DEPLOYMENT.md](./PRODUCTION_DEPLOYMENT.md)

---

## 📚 Storieswewrote Features

✅ **For Customers:**
- Browse storybooks
- Pay with Stripe
- Automatic printing via Lulu
- Order tracking

✅ **For You (Admin):**
- https://storieswewrote.com/admin/login
- View all orders
- Manage books
- Track revenue
- Monitor printings

---

## 🎯 Next Steps

1. Set up local development (above)
2. Test everything works
3. Buy domain `storieswewrote.com`
4. Deploy to production
5. Start selling! 🎉

---

**Questions?** Check guides or reach out! 💬
