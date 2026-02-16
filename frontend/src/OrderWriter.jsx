import React, { useState } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, TextField, Button, Table, TableBody, 
  TableCell, TableContainer, TableHead, TableRow, IconButton, 
  Autocomplete, Chip, Stack
} from '@mui/material';
import { Delete, AddShoppingCart, Save } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function OrderWriter() {
  const [customers, setCustomers] = useState([]);
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [products, setProducts] = useState([]);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [qty, setQty] = useState(1);
  const [cart, setCart] = useState([]);

  // --- SEARCH LOGIC ---
  const handleCustomerSearch = async (event, value) => {
    if (!value) return;
    try {
      const res = await axios.get(`${API_URL}/search_customers?term=${value}`);
      setCustomers(res.data);
    } catch (err) { console.error(err); }
  };

  const handleProductSearch = async (event, value) => {
    if (!value) return;
    try {
      const custId = selectedCustomer ? selectedCustomer.id : '';
      const res = await axios.get(`${API_URL}/search_products?term=${value}&customer_id=${custId}`);
      setProducts(res.data);
    } catch (err) { console.error(err); }
  };

  // --- CART LOGIC ---
  const addToCart = () => {
    if (!selectedProduct) return alert("Select a product first!");
    if (qty < 1) return alert("Quantity must be 1+");
    
    // ✅ FIX: We now use "quantity" (not "qty") to match the Python Backend
    setCart([...cart, {
      sku: selectedProduct.sku,
      description: selectedProduct.description,
      price: parseFloat(selectedProduct.price),
      quantity: parseInt(qty), 
      total: parseFloat(selectedProduct.price) * parseInt(qty)
    }]);
    
    setSelectedProduct(null);
    setQty(1);
  };

  const removeFromCart = (idx) => setCart(cart.filter((_, i) => i !== idx));

  const submitOrder = async () => {
    if (!selectedCustomer || cart.length === 0) return alert("Missing info!");
    try {
      const res = await axios.post(`${API_URL}/submit_order`, {
        customer_name: selectedCustomer.label,
        items: cart
      });
      if (res.data.status === 'success') {
        alert(`✅ Order #${res.data.order_id} Created!`);
        setCart([]);
        setSelectedCustomer(null);
      } else { 
        alert("Error: " + res.data.message); 
      }
    } catch (err) { 
      alert("Network Error: Is Docker running?"); 
      console.error(err);
    }
  };

  const grandTotal = cart.reduce((acc, item) => acc + item.total, 0);

  return (
    <Box>
      {/* 🟦 HEADER */}
      <Paper sx={{ p: 3, mb: 3, borderLeft: '6px solid #1976d2' }}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems="center" justifyContent="space-between">
          <Box>
            <Typography variant="h5" sx={{ fontWeight: 'bold' }}>
               Write New Order
            </Typography>
            <Typography variant="body2" color="textSecondary">
              Professional Dashboard
            </Typography>
          </Box>
          <Box sx={{ width: { xs: '100%', md: 300 } }}>
            <Autocomplete
              options={customers}
              getOptionLabel={(option) => option.label || ""}
              onInputChange={handleCustomerSearch}
              onChange={(e, val) => setSelectedCustomer(val)}
              renderInput={(params) => <TextField {...params} label="Select Customer" fullWidth />}
            />
          </Box>
        </Stack>
      </Paper>

      {/* 🟩 PRODUCT ENTRY */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems="center">
          
          <Box sx={{ flexGrow: 1, width: '100%' }}>
            <Autocomplete
              value={selectedProduct}
              options={products}
              getOptionLabel={(option) => `[${option.sku}] ${option.description}`}
              onInputChange={handleProductSearch}
              onChange={(e, val) => setSelectedProduct(val)}
              renderInput={(params) => <TextField {...params} label="Find Product" fullWidth />}
            />
          </Box>
          
          <Box sx={{ width: { xs: '100%', md: 100 } }}>
             <TextField label="Price" value={selectedProduct ? `$${selectedProduct.price}` : ''} disabled fullWidth />
          </Box>

          <Box sx={{ width: { xs: '100%', md: 100 } }}>
            <TextField label="Qty" type="number" value={qty} onChange={(e) => setQty(e.target.value)} fullWidth />
          </Box>

          <Box sx={{ width: { xs: '100%', md: 120 } }}>
            <Button variant="contained" color="secondary" fullWidth size="large" onClick={addToCart} startIcon={<AddShoppingCart />}>
              ADD
            </Button>
          </Box>
        </Stack>

        {selectedProduct && (
          <Box sx={{ mt: 2, p: 2, bgcolor: '#e3f2fd', borderRadius: 1, display: 'flex', alignItems: 'center' }}>
            <Typography variant="body1" sx={{ fontWeight: 'bold', color: '#1565c0', mr: 2 }}>
              Active Selection:
            </Typography>
            <Typography variant="body1">
              {selectedProduct.description} 
            </Typography>
            <Chip label={`SKU: ${selectedProduct.sku}`} size="small" sx={{ ml: 2, bgcolor: 'white' }} />
          </Box>
        )}
      </Paper>

      {/* 🟧 TABLE */}
      <TableContainer component={Paper} sx={{ mb: 3 }}>
        <Table>
          <TableHead sx={{ bgcolor: '#eee' }}>
            <TableRow>
              <TableCell>SKU</TableCell>
              <TableCell>Description</TableCell>
              <TableCell align="right">Price</TableCell>
              <TableCell align="center">Qty</TableCell>
              <TableCell align="right">Total</TableCell>
              <TableCell align="center">Action</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {cart.map((row, i) => (
              <TableRow key={i}>
                <TableCell>{row.sku}</TableCell>
                <TableCell>{row.description}</TableCell>
                <TableCell align="right">${row.price.toFixed(2)}</TableCell>
                {/* ✅ FIX: Display "quantity" correctly */}
                <TableCell align="center">{row.quantity}</TableCell>
                <TableCell align="right">${row.total.toFixed(2)}</TableCell>
                <TableCell align="center">
                  <IconButton color="error" onClick={() => removeFromCart(i)}><Delete /></IconButton>
                </TableCell>
              </TableRow>
            ))}
            {cart.length === 0 && (
              <TableRow>
                <TableCell colSpan={6} align="center" sx={{ py: 3, color: 'gray' }}>
                  No items in cart
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>

      {/* ⬛ FOOTER */}
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 3, alignItems: 'center' }}>
        <Typography variant="h4">Total: ${grandTotal.toFixed(2)}</Typography>
        <Button variant="contained" color="success" size="large" onClick={submitOrder} startIcon={<Save />}>
          SUBMIT ORDER
        </Button>
      </Box>
    </Box>
  );
}