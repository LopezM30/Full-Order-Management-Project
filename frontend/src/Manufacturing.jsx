import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Table, TableBody, TableCell, TableContainer, 
  TableHead, TableRow, Button, Chip, Alert
} from '@mui/material';
import { Build, Refresh } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function Manufacturing() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  // LOAD DATA
  useEffect(() => {
    loadDownstock();
  }, []);

  const loadDownstock = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${API_URL}/downstock_list`);
      setItems(Array.isArray(res.data) ? res.data : []);
    } catch (err) { console.error(err); } 
    finally { setLoading(false); }
  };

  // MARK AS DONE
  const handleRestock = async (sku) => {
    if (!window.confirm(`Did you manufacture/find SKU ${sku}? This will notify QC.`)) return;
    
    try {
      await axios.post(`${API_URL}/mark_manufactured`, { sku });
      loadDownstock(); // Refresh list
      alert("✅ Item marked as RESTOCKED. QC can now ship it.");
    } catch (err) { alert("Error updating stock"); }
  };

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 'bold', color: '#d32f2f' }}>
          🔨 Manufacturing / Downstock
        </Typography>
        <Button startIcon={<Refresh />} onClick={loadDownstock}>Refresh</Button>
      </Box>

      {items.length === 0 && !loading && (
        <Alert severity="success" sx={{ mb: 3 }}>
          All caught up! No backorders pending.
        </Alert>
      )}

      <TableContainer component={Paper}>
        <Table>
          <TableHead sx={{ bgcolor: '#eee' }}>
            <TableRow>
              <TableCell><strong>SKU</strong></TableCell>
              <TableCell><strong>Description</strong></TableCell>
              <TableCell align="center"><strong>Total Needed</strong></TableCell>
              <TableCell align="center"><strong>Orders Affected</strong></TableCell>
              <TableCell align="center"><strong>Action</strong></TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {items.map((item) => (
              <TableRow key={item.sku} hover>
                <TableCell><strong>{item.sku}</strong></TableCell>
                <TableCell>{item.description}</TableCell>
                <TableCell align="center">
                  <Chip 
                    label={item.total_needed} 
                    color="error" 
                    sx={{ fontWeight: 'bold', fontSize: '1.1rem' }} 
                  />
                </TableCell>
                <TableCell align="center">{item.order_count}</TableCell>
                <TableCell align="center">
                  <Button 
                    variant="contained" 
                    color="warning" 
                    startIcon={<Build />}
                    onClick={() => handleRestock(item.sku)}
                  >
                    Restock
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  );
}