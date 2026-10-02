const axios = require('axios');

const RPI_PRINT_API_KEY = process.env.RPI_PRINT_API_KEY;
const RPI_PRINT_PRODUCT_SKU = process.env.RPI_PRINT_PRODUCT_SKU;
const RPI_PRINT_BASE_URL = process.env.RPI_PRINT_BASE_URL || 'https://api.rpiprint.com';

const client = axios.create({
  baseURL: RPI_PRINT_BASE_URL,
  headers: {
    Authorization: `Bearer ${RPI_PRINT_API_KEY}`,
    'Content-Type': 'application/json',
  },
});

/**
 * Create a hardcover photo book order via RPi Print API
 * POST /api/rpiprint/create-order
 * @param {Object} req - Express request with body: { imageUrls, shippingAddress, quantity }
 * @param {Object} res - Express response
 */
async function createBookOrder(req, res) {
  try {
    const { imageUrls, shippingAddress, quantity = 1 } = req.body || {};

    // Validate required fields
    if (!imageUrls || !Array.isArray(imageUrls) || imageUrls.length === 0) {
      return res.status(400).json({
        success: false,
        message: 'imageUrls is required and must be a non-empty array',
      });
    }

    if (!shippingAddress || !shippingAddress.name || !shippingAddress.address1 || !shippingAddress.city || !shippingAddress.postalCode || !shippingAddress.country) {
      return res.status(400).json({
        success: false,
        message: 'Complete shipping address is required (name, address1, city, postalCode, country)',
      });
    }

    if (!RPI_PRINT_API_KEY) {
      return res.status(500).json({
        success: false,
        message: 'RPi Print API key not configured',
      });
    }

    if (!RPI_PRINT_PRODUCT_SKU) {
      return res.status(500).json({
        success: false,
        message: 'RPi Print product SKU not configured',
      });
    }

    // Build pages array from image URLs
    const pages = imageUrls.map((url) => ({
      layout: 'single',
      photos: [{ url }],
    }));

    // Build request body for RPi Print API
    const orderBody = {
      product_sku: RPI_PRINT_PRODUCT_SKU,
      quantity,
      pages,
      shipping_address: {
        name: shippingAddress.name,
        address1: shippingAddress.address1,
        address2: shippingAddress.address2 || '',
        city: shippingAddress.city,
        state: shippingAddress.state || '',
        postal_code: shippingAddress.postalCode,
        country: shippingAddress.country,
      },
    };

    // Create order via RPi Print API
    const response = await client.post('/orders', orderBody);

    return res.status(201).json({
      success: true,
      message: 'Order created successfully',
      order_id: response.data.order_id,
      status: response.data.status,
      total_price: response.data.total_price,
      data: response.data,
    });
  } catch (error) {
    console.error('RPi Print API Error:', error.response?.data || error.message);
    return res.status(error.response?.status || 500).json({
      success: false,
      message: error.response?.data?.message || error.message || 'Failed to create order with RPi Print',
    });
  }
}

module.exports = { createBookOrder };
