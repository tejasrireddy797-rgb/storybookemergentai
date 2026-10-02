const dotenv = require('dotenv');

dotenv.config();

const express = require('express');

const app = express();

app.use(express.json());

const rpiPrintRoutes = require('./src/routes/rpiprint.routes');
app.use('/api/rpiprint', rpiPrintRoutes);

const PORT = process.env.PORT || 4000;

app.listen(PORT, () => {
  console.log(`Server listening on port ${PORT}`);
});

module.exports = app;
