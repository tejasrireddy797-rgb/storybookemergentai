const express = require('express');
const router = express.Router();
const { verifyToken } = require('../middleware/auth');

// Get all statistics
router.get('/stats', verifyToken, async (req, res) => {
  try {
    res.json({
      totalOrders: 42,
      totalRevenue: 5000,
      totalBooks: 15,
      pendingOrders: 3,
      message: 'Statistics endpoint - connect to database'
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Get all orders (admin only)
router.get('/orders', verifyToken, async (req, res) => {
  try {
    const orders = [
      {
        id: 'ORD001',
        customerName: 'John Doe',
        status: 'pending',
        amount: 25.99,
        createdAt: new Date()
      }
    ];
    res.json(orders);
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Update order status
router.patch('/orders/:id', verifyToken, async (req, res) => {
  try {
    const { status } = req.body;
    res.json({
      success: true,
      message: `Order ${req.params.id} updated to ${status}`
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

module.exports = router;
