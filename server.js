const dotenv = require('dotenv');

dotenv.config();

const express = require('express');

const app = express();

app.use(express.json());

const rpiPrintRoutes = require('./src/routes/rpiprint.routes');
app.use('/api/rpiprint', rpiPrintRoutes);

const PORT = process.env.PORT || 4000;

if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`RPi Print server listening on port ${PORT}`);
  });
}

module.exports = app;
