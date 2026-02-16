import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Table, TableBody, TableCell, TableContainer, 
  TableHead, TableRow, Button, Chip, Stack, Alert, IconButton, Tooltip
} from '@mui/material';
import { LocalShipping, ArrowBack, RestoreFromTrash, CheckCircle } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function QC() {
  const [view, setView] = useState('list');
  const [orders, setOrders] = useState([]);
  const [activeOrder, setActiveOrder] = useState(null);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  // 1. LOAD QC LIST
  useEffect(() => {
    loadQCList();
  }, []);

  const loadQCList = async () => {
    try {
      const res = await axios.get(`${API_URL}/qc_list`);
      setOrders(Array.isArray(res.data) ? res.data : []);
    } catch (err) { console.error(err); }
  };

  // 2. OPEN ORDER DETAILS
  const openOrder = async (orderId) => {
    try {
      const res = await axios.get(`${API_URL}/qc/${orderId}`);
      setActiveOrder(res.data.order);
      setItems(res.data.items || []);
      setView('detail');
    } catch (err) { alert("Error loading order"); }
  };

  // 3. RECOVER ITEM (If you find a missing item)
  const recoverItem = async (sku) => {
    if(!window.confirm(`Did you find SKU ${sku}? Mark as FOUND?`)) return;
    try {
      await axios.post(`${API_URL}/recover_item`, { 
        order_id: activeOrder.order_id, 
        sku: sku 
      });
      openOrder(activeOrder.order_id); // Refresh data
    } catch (err) { alert("Error updating item"); }
  };

  // 4. SHIP ORDER
  const shipOrder = async () => {
    // Check if there are still missing items
    const missingCount = items.filter(i => i.status === 'DOWNSTOCK').length;
    if (missingCount > 0) {
      if (!window.confirm(`⚠️ WARNING: There are ${missingCount} missing items! Ship anyway?`)) return;
    } else {
      if (!window.confirm("Ready to Ship and Invoice this order?")) return;
    }

    try {
      const res = await axios.post(`${API_URL}/ship_order/${activeOrder.order_id}`);
      if (res.data.status === 'success') {
        alert("✅ Order Shipped! Invoice Created.");
        setView('list');
        loadQCList();
      }
    } catch (err) { alert("Network Error"); }
  };

  // --- RENDER: LIST VIEW ---
  if (view === 'list') {
    return (
      <Box>
        <Typography variant="h4" gutterBottom sx={{ fontWeight: 'bold', color: '#1976d2' }}>
          🔍 Quality Control (QC)
        </Typography>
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
                  <TableCell align="center"><Chip label={o.item_count} /></TableCell>
                  <TableCell align="center">
                    <Button variant="outlined" size="small" onClick={() => openOrder(o.order_id)}>
                      Inspect
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
              {orders.length === 0 && (
                <TableRow><TableCell colSpan={4} align="center" sx={{ py: 4 }}>No orders awaiting QC.</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
      </Box>
    );
  }

  // --- RENDER: DETAIL VIEW ---
  return (
    <Box>
      <Button startIcon={<ArrowBack />} onClick={() => setView('list')} sx={{ mb: 2 }}>Back</Button>

      <Paper sx={{ p: 3, mb: 3, borderTop: '5px solid #ed6c02' }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center">
          <Box>
            <Typography variant="h4">#{activeOrder?.order_id} - {activeOrder?.customer_name}</Typography>
            <Typography color="textSecondary">Verify items. Recover missing stock if found.</Typography>
          </Box>
          <Button 
            variant="contained" 
            color="primary" 
            size="large" 
            startIcon={<LocalShipping />}
            onClick={shipOrder}
            sx={{ height: 50, px: 4 }}
          >
            SHIP & INVOICE
          </Button>
        </Stack>
      </Paper>

      <TableContainer component={Paper}>
        <Table>
          <TableHead sx={{ bgcolor: '#eee' }}>
            <TableRow>
              <TableCell><strong>Status</strong></TableCell>
              <TableCell><strong>SKU</strong></TableCell>
              <TableCell><strong>Description</strong></TableCell>
              <TableCell align="center"><strong>Qty</strong></TableCell>
              <TableCell align="center"><strong>Action</strong></TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {items.map((item) => (
              <TableRow key={item.sku} hover sx={{ bgcolor: item.status === 'DOWNSTOCK' ? '#ffebee' : 'inherit' }}>
                <TableCell>
                  {item.status === 'PICKED' && <Chip label="OK" color="success" size="small" />}
                  {item.status === 'RESTOCKED' && <Chip label="FILLED" color="warning" size="small" />}
                  {item.status === 'DOWNSTOCK' && <Chip label="MISSING" color="error" size="small" />}
                </TableCell>
                <TableCell><strong>{item.sku}</strong></TableCell>
                <TableCell>{item.description}</TableCell>
                <TableCell align="center">{item.quantity}</TableCell>
                <TableCell align="center">
                  {item.status === 'DOWNSTOCK' && (
                    <Tooltip title="Found it? Mark as Picked">
                      <IconButton color="success" onClick={() => recoverItem(item.sku)}>
                        <RestoreFromTrash />
                      </IconButton>
                    </Tooltip>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  );
}