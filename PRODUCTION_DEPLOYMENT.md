# 🚀 Storieswewrote - Deployment Guide

## ✅ What's Ready

- ✅ Backend with Stripe integration
- ✅ Frontend with checkout & admin dashboard
- ✅ Stripe API keys configured
- ✅ Admin authentication
- ✅ Book management system
- ✅ Order tracking

---

## 📋 Pre-Deployment Checklist

### Backend Configuration ✅
- [x] Stripe Secret Key: `sk_test_51UG5...`
- [x] Stripe Public Key: `pk_test_51UG5...`
- [x] Webhook Secret: `whsec_wRNf...`
- [ ] Lulu API Key (optional for now)
- [ ] Admin email & password
- [ ] JWT Secret
- [ ] MongoDB URI (optional)

---

## 🌐 Step 1: Buy Domain

### Domain: storieswewrote.com

**Registrars:**

1. **Namecheap** (Budget - Recommended)
   - Go to: https://namecheap.com
   - Search: `storieswewrote.com`
   - Price: ~$10/year
   - Buy it!

2. **Google Domains** (Easy)
   - Go to: https://domains.google.com
   - Search: `storieswewrote.com`
   - Price: ~$12/year
   - Buy it!

3. **GoDaddy** (Popular)
   - Go to: https://godaddy.com
   - Search: `storieswewrote.com`
   - Price: ~$12/year
   - Buy it!

**After purchase:** You'll get email confirmation. Keep registrar open for next steps.

---

## 🖥️ Step 2: Deploy Backend

### Option A: Railway (Recommended - Easiest)

```bash
# 1. Install Railway CLI
npm install -g @railway/cli

# 2. Login to Railway
railway login

# 3. From project root, initialize
railway init

# 4. Select "Backend" when prompted

# 5. Add environment variables
railway variables set STRIPE_SECRET_KEY=sk_test_51UG5cJQ1t7JpgabuNldUnYHJF2dhH4WxOfBDhVk8ISvSxK61ktuAuNfJM0zlVl6ftoZOgLxtnO18DZwurY9vFOlV00mKdS2zyQ
railway variables set STRIPE_PUBLIC_KEY=pk_test_51UG5cJQ1t7JpgabuUpBI5AZEbwyCLxo3P31OcIdyVx8DEpdhFN83uOBUblq1mPnEAudgdg7qjkMCmbNdbgGosr2200msm5UpWU
railway variables set STRIPE_WEBHOOK_SECRET=whsec_wRNftLajMZNeslQOP6vEPm4iVx5NlZ6z

# 6. Deploy
railway up
```

**Result:** Your backend URL will be like `https://api.storieswewrote.com` (after domain setup)

---

### Option B: Render (Free Tier)

1. Go to: https://render.com
2. Click "New +" → "Web Service"
3. Connect your GitHub repo
4. Fill in:
   - **Name**: `storieswewrote-backend`
   - **Environment**: `Node`
   - **Build Command**: `cd backend && npm install`
   - **Start Command**: `cd backend && npm start`
5. Add environment variables (same keys as above)
6. Click "Create Web Service"

---

## 🎨 Step 3: Deploy Frontend

### Option A: Vercel (Recommended for React)

```bash
# 1. Install Vercel CLI
npm install -g vercel

# 2. From frontend folder
cd frontend

# 3. Deploy
vercel

# 4. When asked:
#    - Scope: Your account
#    - Project name: storieswewrote
#    - Framework: React
```

**Result:** Your frontend URL will be like `https://storieswewrote.vercel.app`

---

### Option B: Netlify

1. Go to: https://netlify.com
2. Click "Add new site" → "Import an existing project"
3. Connect GitHub
4. Select your repo
5. Fill in:
   - **Base directory**: `frontend`
   - **Build command**: `npm run build`
   - **Publish directory**: `build`
6. Click "Deploy site"

---

## 🔗 Step 4: Connect Domain to Vercel

### After deploying frontend to Vercel:

1. Go to Vercel Dashboard: https://vercel.com/dashboard
2. Select your **storieswewrote** project
3. Click **Settings** → **Domains**
4. Add domain: `storieswewrote.com`
5. Also add: `www.storieswewrote.com`

### Vercel will show DNS records:

```
Type: A
Name: @
Value: 76.76.19.20

Type: CNAME
Name: www
Value: cname.vercel-dns.com
```

### Add DNS records to your domain registrar:

**If using Namecheap:**
1. Go to Namecheap → Dashboard
2. Select `storieswewrote.com`
3. Click "Manage"
4. Go to "Advanced DNS"
5. Add the records Vercel provided
6. Save

**Wait 24-48 hours** for DNS propagation.

---

## 🔗 Step 5: Connect Backend Domain

### Connect API subdomain (Optional but recommended):

```
Backend at: api.storieswewrote.com
```

**If using Railway:**
1. Railway Dashboard → Your Project
2. Settings → Domain
3. Add: `api.storieswewrote.com`
4. Railway shows DNS record
5. Add to domain registrar (same as above)

---

## 🔗 Step 6: Connect Frontend to Backend

### Update Frontend `.env.local`:

```bash
REACT_APP_API_URL=https://api.storieswewrote.com
```

Or if no subdomain:
```bash
REACT_APP_API_URL=https://storieswewrote.com/api
```

Then redeploy frontend.

---

## ✅ Step 7: Test Everything

### Test Backend:
```bash
curl https://api.storieswewrote.com/api/health
```

Expected:
```json
{
  "status": "Backend is running",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Test Admin Login:
1. Go to: `https://storieswewrote.com/admin/login`
2. Email: `admin@storybook.com`
3. Password: (your password from .env)
4. Should see dashboard

### Test Customer Checkout:
1. Go to: `https://storieswewrote.com/`
2. Select a book
3. Click "Proceed to Payment"
4. Use test card: `4242 4242 4242 4242`
5. Expiry: `12/34`
6. CVC: `567`

---

## 💰 Step 8: Enable Live Payments

When ready for real transactions:

### Get Live Keys from Stripe:

1. Go to Stripe Dashboard: https://dashboard.stripe.com
2. Switch to **Live Mode** (top right)
3. Copy **Live Secret Key** (starts with `sk_live_`)
4. Copy **Live Publishable Key** (starts with `pk_live_`)
5. Get **Live Webhook Secret**

### Update Backend:

```bash
# Using Railway:
railway variables set STRIPE_SECRET_KEY=sk_live_...
railway variables set STRIPE_PUBLIC_KEY=pk_live_...
```

**⚠️ IMPORTANT:** Only use live keys when fully tested!

---

## 📊 Your Production URLs

| Component | URL | Access |
|-----------|-----|--------|
| **Store** | `https://storieswewrote.com/` | Customers |
| **Admin** | `https://storieswewrote.com/admin/login` | You |
| **API** | `https://api.storieswewrote.com` | Backend |
| **Health** | `https://api.storieswewrote.com/api/health` | Test |

---

## 🔐 Security Checklist

- [ ] Domain purchased and configured
- [ ] Backend deployed to Railway/Render
- [ ] Frontend deployed to Vercel
- [ ] Domain DNS records added
- [ ] HTTPS enabled (automatic)
- [ ] Admin login tested
- [ ] Test payment works
- [ ] Live Stripe keys ready
- [ ] Changed default admin password
- [ ] Updated JWT secret

---

## 🐛 Troubleshooting

### Payment not working?
```
1. Verify Stripe keys in backend .env
2. Check /api/health returns 200
3. Check browser console for errors
4. Verify webhook in Stripe dashboard
```

### Domain not connecting?
```
1. DNS takes 24-48 hours to propagate
2. Verify DNS records in registrar
3. Try: nslookup storieswewrote.com
4. Clear browser cache
```

### Admin login fails?
```
1. Clear browser cache
2. Verify ADMIN_EMAIL in .env
3. Check backend logs
4. Restart backend
```

---

## 📞 Quick Links

- **Stripe Dashboard**: https://dashboard.stripe.com
- **Railway Dashboard**: https://railway.app/dashboard
- **Vercel Dashboard**: https://vercel.com/dashboard
- **GitHub Repo**: https://github.com/tejasrireddy797-rgb/storybookemergentai
- **Your Store**: https://storieswewrote.com
- **Admin Panel**: https://storieswewrote.com/admin/login

---

## 🎉 Next Steps

1. ✅ Buy domain: `storieswewrote.com`
2. ✅ Deploy backend to Railway
3. ✅ Deploy frontend to Vercel
4. ✅ Connect domain
5. ✅ Test all features
6. ✅ Enable live payments
7. ✅ Go live!

---

**Your storybook store "Storieswewrote" is ready to launch!** 🚀
