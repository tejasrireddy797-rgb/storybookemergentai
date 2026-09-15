const express = require('express');
const router = express.Router();

// Get all books
router.get('/', async (req, res) => {
  try {
    const books = [
      {
        id: 1,
        title: 'Sample Storybook',
        author: 'Test Author',
        price: 19.99,
        description: 'A beautiful storybook',
        pages: 100,
        format: 'hardcover',
        luluId: 'lulu_123'
      }
    ];
    res.json(books);
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Get single book
router.get('/:id', async (req, res) => {
  try {
    res.json({
      id: req.params.id,
      title: 'Sample Storybook',
      author: 'Test Author',
      price: 19.99,
      description: 'A beautiful storybook'
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Create book (admin only)
router.post('/', async (req, res) => {
  try {
    const { title, author, price, description } = req.body;
    res.status(201).json({
      success: true,
      message: 'Book created successfully',
      book: { title, author, price, description }
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

module.exports = router;
