const express = require('express');
const axios = require('axios');
const router = express.Router();

const luluClient = axios.create({
  baseURL: process.env.LULU_API_BASE_URL,
  headers: {
    'Authorization': `Bearer ${process.env.LULU_API_KEY}`,
    'Content-Type': 'application/json'
  }
});

// Create print order on Lulu
router.post('/create-order', async (req, res) => {
  try {
    const { bookId, quantity, customerEmail, customerName } = req.body;

    const orderData = {
      external_id: `ORDER-${Date.now()}`,
      production_delay: 'none',
      shipping_address: {
        name: customerName,
        email: customerEmail
      },
      line_items: [
        {
          product_id: bookId,
          quantity: quantity || 1
        }
      ]
    };

    // Uncomment when you have actual Lulu API key
    // const response = await luluClient.post('/orders/', orderData);
    // res.json(response.data);

    // Mock response for now
    res.json({
      success: true,
      message: 'Order sent to Lulu for printing',
      orderId: `LULU-${Date.now()}`,
      status: 'pending_payment'
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Get Lulu order status
router.get('/order-status/:orderId', async (req, res) => {
  try {
    // Mock response
    res.json({
      orderId: req.params.orderId,
      status: 'printing',
      estimatedDelivery: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000)
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

module.exports = router;
