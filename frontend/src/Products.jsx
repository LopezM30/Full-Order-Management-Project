import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Table, TableBody, TableCell, TableContainer, 
  TableHead, TableRow, Button, TextField, Stack, Alert, InputAdornment, IconButton, Dialog, DialogTitle, DialogContent, DialogActions, Tabs, Tab
} from '@mui/material';
import { Search, Save, TrendingUp, AddCircle, CloudUpload } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function Products() {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState('');
  const [editing, setEditing] = useState({});
  
  // Bulk Price Dialog
  const [openBulk, setOpenBulk] = useState(false);
  const [bulkPercent, setBulkPercent] = useState('');
  const [bulkFilter, setBulkFilter] = useState('');

  // Add Item Dialog
  const [openAdd, setOpenAdd] = useState(false);
  const [addTab, setAddTab] = useState(0); // 0=Single, 1=CSV
  
  // Single Add State
  const [newItem, setNewItem] = useState({ sku: '', name: '', price: '' });
  
  // CSV Import State
  const [csvFile, setCsvFile] = useState(null);

  useEffect(() => { loadProducts(); }, [search]);

  const loadProducts = async () => {
    try {
      const res = await axios.get(`${API_URL}/products_manager?search=${search}`);
      setProducts(res.data);
    } catch (err) { console.error(err); }
  };

  // --- PRICE UPDATES ---
  const handlePriceChange = (sku, val) => setEditing({ ...editing, [sku]: val });
  
  const savePrice = async (sku) => {
    if (!editing[sku]) return;
    try {
      await axios.post(`${API_URL}/update_single_price`, { sku, price: editing[sku] });
      alert("✅ Price Updated!");
      setEditing({ ...editing, [sku]: null });
      loadProducts();
    } catch (err) { alert("Error updating price"); }
  };

  const runBulkUpdate = async () => {
    if (!bulkPercent) return alert("Enter %");
    if (!window.confirm("Are you sure?")) return;
    try {
      await axios.post(`${API_URL}/bulk_price_update`, { percent: bulkPercent, filter: bulkFilter });
      alert("✅ Done!");
      setOpenBulk(false);
      loadProducts();
    } catch (err) { alert("Error"); }
  };

  // --- ADD NEW ITEM ---
  const handleAddItem = async () => {
    if(!newItem.sku || !newItem.name || !newItem.price) return alert("Fill all fields");
    try {
      const res = await axios.post(`${API_URL}/add_product`, newItem);
      if(res.data.status === 'success') {
        alert("✅ Item Added!");
        setOpenAdd(false);
        setNewItem({ sku: '', name: '', price: '' });
        loadProducts();
      } else { alert("Error: " + res.data.message); }
    } catch (err) { alert("Network Error"); }
  };

  // --- IMPORT CSV ---
  const handleCsvUpload = async () => {
    if(!csvFile) return alert("Select File");
    const formData = new FormData();
    formData.append('file', csvFile);
    try {
      const res = await axios.post(`${API_URL}/import_products_csv`, formData);
      alert(`✅ Imported ${res.data.count} items!`);
      setOpenAdd(false);
      loadProducts();
    } catch (err) { alert("Import Error"); }
  };

  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 'bold', color: '#1976d2' }}>
          🏷️ Product Pricing Manager
        </Typography>
        <Stack direction="row" spacing={2}>
          <Button variant="contained" color="success" startIcon={<AddCircle />} onClick={() => setOpenAdd(true)}>
            Add Products
          </Button>
          <Button variant="contained" color="warning" startIcon={<TrendingUp />} onClick={() => setOpenBulk(true)}>
            Bulk Price Tool
          </Button>
        </Stack>
      </Stack>

      <Paper sx={{ p: 2, mb: 3 }}>
        <TextField fullWidth label="Search Products (SKU or Name)" variant="outlined" value={search} onChange={(e) => setSearch(e.target.value)} InputProps={{ startAdornment: (<InputAdornment position="start"><Search /></InputAdornment>) }} />
      </Paper>

      <TableContainer component={Paper}>
        <Table>
          <TableHead sx={{ bgcolor: '#eee' }}>
            <TableRow>
              <TableCell><strong>SKU</strong></TableCell>
              <TableCell><strong>Description</strong></TableCell>
              <TableCell><strong>Current Price</strong></TableCell>
              <TableCell><strong>Update</strong></TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {products.map((p) => {
              // ✅ FIX: Force price to be a number safely
              const safePrice = parseFloat(p.basePrice || 0);
              
              return (
                <TableRow key={p.internalSKU}>
                  <TableCell>{p.internalSKU}</TableCell>
                  <TableCell>{p.name}</TableCell>
                  <TableCell>
                    <TextField 
                      size="small" 
                      type="number"
                      InputProps={{ startAdornment: '$' }}
                      // ✅ FIX: Use safePrice here
                      defaultValue={safePrice.toFixed(2)}
                      onChange={(e) => handlePriceChange(p.internalSKU, e.target.value)}
                      sx={{ width: 120 }}
                    />
                  </TableCell>
                  <TableCell>
                    {editing[p.internalSKU] && (<IconButton color="primary" onClick={() => savePrice(p.internalSKU)}><Save /></IconButton>)}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </TableContainer>

      {/* ADD ITEM DIALOG */}
      <Dialog open={openAdd} onClose={() => setOpenAdd(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Add New Products</DialogTitle>
        <DialogContent>
          <Tabs value={addTab} onChange={(e, v) => setAddTab(v)} sx={{ mb: 2 }}>
            <Tab label="Single Item" />
            <Tab label="CSV Import" />
          </Tabs>

          {addTab === 0 ? (
            <Box>
              <TextField fullWidth label="Internal SKU" sx={{ mb: 2 }} value={newItem.sku} onChange={(e) => setNewItem({...newItem, sku: e.target.value})} />
              <TextField fullWidth label="Product Name / Description" sx={{ mb: 2 }} value={newItem.name} onChange={(e) => setNewItem({...newItem, name: e.target.value})} />
              <TextField fullWidth label="Base Price" type="number" InputProps={{ startAdornment: '$' }} value={newItem.price} onChange={(e) => setNewItem({...newItem, price: e.target.value})} />
              <Button variant="contained" fullWidth onClick={handleAddItem} sx={{ mt: 2 }}>Save Item</Button>
            </Box>
          ) : (
            <Box sx={{ textAlign: 'center', p: 2 }}>
              <Typography gutterBottom>Upload a CSV file with headers: <strong>SKU, Name, Price</strong></Typography>
              <Button variant="outlined" component="label" startIcon={<CloudUpload />} sx={{ my: 2 }}>
                Select CSV File
                <input type="file" hidden accept=".csv" onChange={(e) => setCsvFile(e.target.files[0])} />
              </Button>
              {csvFile && <Typography color="primary">{csvFile.name}</Typography>}
              <Button variant="contained" fullWidth color="success" onClick={handleCsvUpload} disabled={!csvFile} sx={{ mt: 2 }}>Upload & Import</Button>
            </Box>
          )}
        </DialogContent>
        <DialogActions><Button onClick={() => setOpenAdd(false)}>Close</Button></DialogActions>
      </Dialog>

      {/* BULK PRICE DIALOG */}
      <Dialog open={openBulk} onClose={() => setOpenBulk(false)}>
        <DialogTitle>📈 Bulk Price Increase</DialogTitle>
        <DialogContent>
          <TextField fullWidth label="Percentage Increase %" type="number" sx={{ mt: 2 }} value={bulkPercent} onChange={(e) => setBulkPercent(e.target.value)} />
          <TextField fullWidth label="Filter by Name (Optional)" sx={{ mt: 2 }} placeholder="e.g. Dropshot" value={bulkFilter} onChange={(e) => setBulkFilter(e.target.value)} />
          {bulkFilter ? <Alert severity="info" sx={{ mt: 2 }}>Only items matching "{bulkFilter}" will change.</Alert> : <Alert severity="error" sx={{ mt: 2 }}>⚠️ WARNING: This will update ALL PRODUCTS.</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenBulk(false)}>Cancel</Button>
          <Button variant="contained" color="error" onClick={runBulkUpdate}>APPLY</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}