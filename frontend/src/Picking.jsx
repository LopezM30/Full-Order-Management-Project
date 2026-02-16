import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Table, TableBody, TableCell, TableContainer, 
  TableHead, TableRow, Button, Checkbox, Chip, Stack, Alert
} from '@mui/material';
import { CheckCircle, ArrowBack } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function Picking() {
  const [view, setView] = useState('list');
  const [orders, setOrders] = useState([]);
  const [activeOrder, setActiveOrder] = useState(null);
  const [items, setItems] = useState([]);
  const [checkedItems, setCheckedItems] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => { loadPickingList(); }, []);

  const loadPickingList = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${API_URL}/picking_list`);
      if (Array.isArray(res.data)) setOrders(res.data);
      else setOrders([]);
      setError('');
    } catch (err) { setError('Could not load orders.'); } 
    finally { setLoading(false); }
  };

  const openOrder = async (orderId) => {
    setLoading(true);
    try {
      const res = await axios.get(`${API_URL}/picking/${orderId}`);
      setActiveOrder(res.data.order);
      setItems(res.data.items || []);
      setCheckedItems({});
      setView('detail');
    } catch (err) { alert("Error loading order"); } 
    finally { setLoading(false); }
  };

  const toggleCheck = (sku) => {
    setCheckedItems(prev => ({ ...prev, [sku]: !prev[sku] }));
  };

  const finishPicking = async () => {
    const picked = [];
    const downstock = [];
    items.forEach(item => {
      if (checkedItems[item.sku]) picked.push(item.sku);
      else downstock.push(item.sku);
    });

    if (!window.confirm(`Complete Order?\n✅ Picked: ${picked.length}\n⚠️ Downstock: ${downstock.length}`)) return;

    try {
      await axios.post(`${API_URL}/complete_picking`, {
        order_id: activeOrder.order_id,
        picked: picked,
        downstock: downstock
      });
      alert("✅ Saved!");
      setView('list');
      loadPickingList();
    } catch (err) { alert("Error saving."); }
  };

  if (view === 'list') {
    return (
      <Box>
        <Typography variant="h4" gutterBottom sx={{ fontWeight: 'bold', color: '#1976d2' }}>📦 Picking List</Typography>
        {error && <Alert severity="error">{error}</Alert>}
        <TableContainer component={Paper}>
          <Table>
            <TableHead sx={{ bgcolor: '#eee' }}>
              <TableRow>
                <TableCell><strong>ID</strong></TableCell>
                <TableCell><strong>Customer</strong></TableCell>
                <TableCell align="center"><strong>Items</strong></TableCell>
                <TableCell align="center"><strong>Action</strong></TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {orders.map((o) => (
                <TableRow key={o.order_id} hover>
                  <TableCell>#{o.order_id}</TableCell>
                  <TableCell>{o.customer_name}</TableCell>
                  <TableCell align="center"><Chip label={o.item_count} color="primary" size="small" /></TableCell>
                  <TableCell align="center">
                    <Button variant="contained" size="small" onClick={() => openOrder(o.order_id)}>Start Picking</Button>
                  </TableCell>
                </TableRow>
              ))}
              {orders.length === 0 && <TableRow><TableCell colSpan={4} align="center" sx={{ py: 4 }}>No orders.</TableCell></TableRow>}
            </TableBody>
          </Table>
        </TableContainer>
      </Box>
    );
  }

  return (
    <Box>
      <Button startIcon={<ArrowBack />} onClick={() => setView('list')} sx={{ mb: 2 }}>Back</Button>
      <Paper sx={{ p: 3, mb: 3, borderTop: '5px solid #2e7d32' }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center">
          <Box>
            <Typography variant="h4">#{activeOrder?.order_id} - {activeOrder?.customer_name}</Typography>
            <Typography color="textSecondary">Check items to pack. Unchecked = Downstock.</Typography>
          </Box>
          <Button variant="contained" color="success" size="large" startIcon={<CheckCircle />} onClick={finishPicking}>FINISH</Button>
        </Stack>
      </Paper>
      <TableContainer component={Paper}>
        <Table>
          <TableHead sx={{ bgcolor: '#eee' }}>
            <TableRow>
              <TableCell padding="checkbox"><strong>Pack</strong></TableCell>
              <TableCell><strong>Our SKU</strong></TableCell>
              <TableCell><strong>Cust. SKU</strong></TableCell> {/* ✅ NEW COLUMN */}
              <TableCell><strong>Description</strong></TableCell>
              <TableCell align="center"><strong>Qty</strong></TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {items.map((item) => (
              <TableRow key={item.sku} hover onClick={() => toggleCheck(item.sku)} sx={{ cursor: 'pointer', bgcolor: checkedItems[item.sku] ? '#e8f5e9' : 'inherit' }}>
                <TableCell padding="checkbox"><Checkbox checked={!!checkedItems[item.sku]} color="success" /></TableCell>
                <TableCell><strong>{item.sku}</strong></TableCell>
                <TableCell>{item.customer_sku || '-'}</TableCell> {/* ✅ DISPLAY CUST SKU */}
                <TableCell>{item.description}</TableCell>
                <TableCell align="center"><Chip label={item.quantity} sx={{ fontWeight: 'bold' }} /></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  );
}