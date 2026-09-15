# Storybook Backend API

Node.js backend for the storybook selling platform with Stripe payment processing and Lulu on-demand printing.

## Setup

### 1. Install Dependencies
```bash
cd backend
npm install
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
```

Edit `.env` and add:
- Stripe API keys (from https://dashboard.stripe.com)
- Lulu API key (from https://developer.lulu.com)
- MongoDB URI (for database)
- Admin email and password
- JWT secret

### 3. Start Development Server
```bash
npm run dev
```

Server runs on `http://localhost:5000`

## API Endpoints

### Authentication
- `POST /api/auth/login` - Admin login
- `POST /api/auth/verify` - Verify JWT token

### Books
- `GET /api/books` - Get all books
- `GET /api/books/:id` - Get single book
- `POST /api/books` - Create book (admin only)

### Payments (Stripe)
- `POST /api/payments/create-payment-intent` - Create payment
- `POST /api/payments/confirm-payment` - Confirm payment
- `POST /api/payments/webhook` - Stripe webhook

### Orders
- `POST /api/orders` - Create order
- `GET /api/orders/:orderId` - Get order details

### Lulu Integration
- `POST /api/lulu/create-order` - Send to Lulu for printing
- `GET /api/lulu/order-status/:orderId` - Get print status

### Admin Dashboard
- `GET /api/admin/stats` - Get statistics
- `GET /api/admin/orders` - Get all orders
- `PATCH /api/admin/orders/:id` - Update order status

## Next Steps

1. **Connect MongoDB** for persistent storage
2. **Implement full authentication** with database
3. **Add Lulu API integration** with real API key
4. **Create admin dashboard** frontend
5. **Deploy to production** (Heroku, Railway, etc.)

## Environment Variables Needed

```
PORT=5000
NODE_ENV=development
MONGODB_URI=your_mongodb_connection_string
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLIC_KEY=pk_test_...
LULU_API_KEY=your_lulu_key
JWT_SECRET=your_secret_key
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=hashed_password
FRONTEND_URL=http://localhost:3000
```
