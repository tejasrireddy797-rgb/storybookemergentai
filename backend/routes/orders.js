const express = require('express');
const router = express.Router();
const stripe = require('stripe')(process.env.STRIPE_SECRET_KEY);
const axios = require('axios');

// Create order (Book + Payment + Lulu Print)
router.post('/', async (req, res) => {
  try {
    const { bookId, quantity, customerEmail, customerName, amount } = req.body;

    // Step 1: Create Stripe payment intent
    const paymentIntent = await stripe.paymentIntents.create({
      amount: Math.round(amount * 100),
      currency: 'usd',
      metadata: { bookId, quantity }
    });

    // Step 2: Prepare Lulu order data
    const luluOrderData = {
      external_id: paymentIntent.id,
      customer_email: customerEmail,
      customer_name: customerName,
      product_id: bookId,
      quantity: quantity
    };

    res.json({
      success: true,
      orderId: paymentIntent.id,
      clientSecret: paymentIntent.client_secret,
      luluOrder: luluOrderData,
      message: 'Order created, proceed to payment'
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Get order details
router.get('/:orderId', async (req, res) => {
  try {
    res.json({
      orderId: req.params.orderId,
      status: 'processing',
      items: [],
      totalAmount: 0
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

module.exports = router;
