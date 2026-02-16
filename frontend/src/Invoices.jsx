import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Table, TableBody, TableCell, TableContainer, 
  TableHead, TableRow, Button, Checkbox, IconButton, Stack, Divider
} from '@mui/material';
import { Print, Visibility } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function Invoices() {
  const [view, setView] = useState('list');
  const [invoices, setInvoices] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [batchData, setBatchData] = useState([]);

  useEffect(() => { loadInvoices(); }, []);

  const loadInvoices = async () => {
    try {
      const res = await axios.get(`${API_URL}/invoices_list`);
      setInvoices(Array.isArray(res.data) ? res.data : []);
    } catch (err) { console.error(err); }
  };

  const handleSelect = (id) => {
    if (selectedIds.includes(id)) setSelectedIds(selectedIds.filter(i => i !== id));
    else setSelectedIds([...selectedIds, id]);
  };

  const handleSelectAll = (e) => {
    if (e.target.checked) setSelectedIds(invoices.map(i => i.id));
    else setSelectedIds([]);
  };

  const handlePrintBatch = async () => {
    if (selectedIds.length === 0) return alert("Select at least one invoice!");
    try {
      const res = await axios.post(`${API_URL}/invoices_batch`, { ids: selectedIds });
      setBatchData(res.data);
      setView('print_batch');
      setTimeout(() => window.print(), 500);
    } catch (err) { alert("Error fetching batch data"); }
  };

  if (view === 'list') {
    return (
      <Box>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
          <Typography variant="h4" sx={{ fontWeight: 'bold', color: '#1976d2' }}>💰 Invoice History</Typography>
          <Button variant="contained" startIcon={<Print />} onClick={handlePrintBatch} disabled={selectedIds.length === 0}>
            Print Selected ({selectedIds.length})
          </Button>
        </Stack>
        <TableContainer component={Paper}>
          <Table>
            <TableHead sx={{ bgcolor: '#eee' }}>
              <TableRow>
                <TableCell padding="checkbox"><Checkbox onChange={handleSelectAll} checked={invoices.length > 0 && selectedIds.length === invoices.length} /></TableCell>
                <TableCell><strong>Invoice #</strong></TableCell>
                <TableCell><strong>Customer</strong></TableCell>
                <TableCell><strong>Date</strong></TableCell>
                <TableCell align="right"><strong>Total</strong></TableCell>
                <TableCell align="center"><strong>Action</strong></TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {invoices.map((inv) => (
                <TableRow key={inv.id} hover selected={selectedIds.includes(inv.id)}>
                  <TableCell padding="checkbox"><Checkbox checked={selectedIds.includes(inv.id)} onChange={() => handleSelect(inv.id)} /></TableCell>
                  <TableCell>#{inv.id}</TableCell>
                  <TableCell>{inv.customer_name}</TableCell>
                  <TableCell>{new Date(inv.created_at).toLocaleDateString()}</TableCell>
                  <TableCell align="right"><strong>${inv.total_amount}</strong></TableCell>
                  <TableCell align="center">
                    <IconButton onClick={() => { setSelectedIds([inv.id]); handlePrintBatch(); }}><Visibility /></IconButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      </Box>
    );
  }

  return (
    <Box>
      <style>{`
        @media print {
          .no-print, header, nav, button { display: none !important; }
          body, html, #root { margin: 0; padding: 0; background: white; width: 100%; }
          .invoice-page { page-break-after: always; padding: 40px; min-height: 100vh; position: absolute; top:0; left:0; width: 100%; }
          @page { margin: 0; }
        }
      `}</style>
      <Box className="no-print" sx={{ p: 2, bgcolor: '#eee', mb: 2, display: 'flex', gap: 2 }}>
        <Button variant="outlined" onClick={() => setView('list')}>← Back to List</Button>
        <Button variant="contained" onClick={() => window.print()}>🖨️ Print Now</Button>
      </Box>
      {batchData.map((inv) => (
        <Box key={inv.id} className="invoice-page" sx={{ bgcolor: 'white', p: 5, mb: 5, borderBottom: '1px dashed #ccc' }}>
          <Stack direction="row" justifyContent="space-between" alignItems="flex-start" sx={{ mb: 4 }}>
            <Box>
               <Typography variant="h3" sx={{ fontWeight: 'bold', color: '#000' }}>INVOICE</Typography>
               <Typography variant="h6" color="textSecondary">#{inv.id}</Typography>
               <Typography variant="subtitle1" sx={{ mt: 1 }}>{new Date(inv.created_at).toLocaleDateString()}</Typography>
            </Box>
            <Box sx={{ textAlign: 'right' }}>
              <Typography variant="h5" sx={{ fontWeight: 'bold', color: '#1976d2' }}>LEAD MASTERS</Typography>
              <Typography variant="body2">123 Fishing Way</Typography>
              <Typography variant="body2">Hesperia, CA 92345</Typography>
              <Typography variant="body2">(555) 123-4567</Typography>
            </Box>
          </Stack>
          <Divider sx={{ mb: 4, bgcolor: 'black' }} />
          <Stack direction="row" spacing={10} sx={{ mb: 6 }}>
            <Box sx={{ flex: 1 }}>
              <Typography variant="subtitle2" color="gray" sx={{ letterSpacing: 1, borderBottom: '1px solid #ccc', mb: 1 }}>BILL TO:</Typography>
              <Typography variant="h6" sx={{ fontWeight: 'bold' }}>{inv.customer_name}</Typography>
            </Box>
            <Box sx={{ flex: 1 }}>
              <Typography variant="subtitle2" color="gray" sx={{ letterSpacing: 1, borderBottom: '1px solid #ccc', mb: 1 }}>SHIP TO:</Typography>
              <Typography variant="body1" sx={{ whiteSpace: 'pre-line' }}>{inv.ship_to_address || "Same as Bill To"}</Typography>
            </Box>
          </Stack>
          <TableContainer sx={{ mb: 2 }}>
            <Table size="small">
              <TableHead>
                <TableRow sx={{ borderBottom: '2px solid black' }}>
                  <TableCell><strong>OUR SKU</strong></TableCell>
                  <TableCell><strong>CUST SKU</strong></TableCell> {/* ✅ NEW COLUMN */}
                  <TableCell><strong>DESCRIPTION</strong></TableCell>
                  <TableCell align="center"><strong>QTY</strong></TableCell>
                  <TableCell align="right"><strong>PRICE</strong></TableCell>
                  <TableCell align="right"><strong>TOTAL</strong></TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {inv.items.map((item, i) => {
                   const price = parseFloat(item.unit_price) || 0;
                   const total = parseFloat(item.total) || 0;
                   return (
                    <TableRow key={i}>
                      <TableCell>{item.sku}</TableCell>
                      <TableCell>{item.customer_sku || '-'}</TableCell> {/* ✅ SHOW CUST SKU */}
                      <TableCell>{item.description}</TableCell>
                      <TableCell align="center">{item.quantity}</TableCell>
                      <TableCell align="right">${price.toFixed(2)}</TableCell>
                      <TableCell align="right">${total.toFixed(2)}</TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>
          <Divider sx={{ mb: 2, bgcolor: 'black' }} />
          <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
             <Typography variant="h5">Total: <strong>${parseFloat(inv.total_amount).toFixed(2)}</strong></Typography>
          </Box>
        </Box>
      ))}
    </Box>
  );
}