import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Table, TableBody, TableCell, TableContainer, 
  TableHead, TableRow, Button, TextField, Stack, IconButton, Dialog, 
  DialogTitle, DialogContent, DialogActions, Grid, Tabs, Tab
} from '@mui/material';
import { Search, Edit, AddBusiness, Store, CloudUpload } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function Customers() {
  const [customers, setCustomers] = useState([]);
  const [search, setSearch] = useState('');
  const [openDialog, setOpenDialog] = useState(false);
  const [tab, setTab] = useState(0); 
  
  // ✅ UPDATED FORM STRUCTURE (Matching CSV Order)
  const emptyForm = {
    customerID: null,
    priceGroupCode: '',
    companyName: '',
    contactName: '',
    email: '',
    phone: '',
    addressLine1: '',
    city: '',
    state: '',
    zipCode: '',
    routeID: '',
    netCode: '',
    oldCode: ''
  };
  const [formData, setFormData] = useState(emptyForm);
  const [csvFile, setCsvFile] = useState(null);

  useEffect(() => { loadCustomers(); }, [search]);

  const loadCustomers = async () => {
    try {
      const res = await axios.get(`${API_URL}/customers_manager?search=${search}`);
      setCustomers(res.data);
    } catch (err) { console.error(err); }
  };

  const handleOpen = (cust = null) => {
    setFormData(cust || emptyForm);
    setTab(0);
    setOpenDialog(true);
  };

  const handleSave = async () => {
    const endpoint = formData.customerID ? '/update_customer' : '/add_customer';
    try {
      await axios.post(`${API_URL}${endpoint}`, formData);
      alert("✅ Saved Successfully!");
      setOpenDialog(false);
      loadCustomers();
    } catch (err) { alert("Error saving customer."); }
  };

  const handleCsvUpload = async () => {
    if(!csvFile) return alert("Select File");
    const data = new FormData();
    data.append('file', csvFile);
    try {
      const res = await axios.post(`${API_URL}/import_customers_csv`, data);
      alert(`✅ Imported ${res.data.count} customers!`);
      setOpenDialog(false);
      loadCustomers();
    } catch (err) { alert("Import Error"); }
  };

  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 'bold', color: '#1976d2' }}>
          🏪 Store Manager
        </Typography>
        <Button variant="contained" color="success" startIcon={<AddBusiness />} onClick={() => handleOpen()}>
          Add New Store
        </Button>
      </Stack>

      <Paper sx={{ p: 2, mb: 3 }}>
        <TextField 
          fullWidth label="Search Stores (Name, Contact, or Price Code)" 
          value={search} onChange={(e) => setSearch(e.target.value)} 
          InputProps={{ startAdornment: <Search sx={{ mr: 1, color: 'gray' }} /> }}
        />
      </Paper>

      <TableContainer component={Paper}>
        <Table>
          <TableHead sx={{ bgcolor: '#eee' }}>
            <TableRow>
              <TableCell><strong>ID</strong></TableCell>
              <TableCell><strong>Price Code</strong></TableCell>
              <TableCell><strong>Company Name</strong></TableCell>
              <TableCell><strong>Contact</strong></TableCell>
              <TableCell><strong>Email</strong></TableCell>
              <TableCell><strong>Phone</strong></TableCell>
              <TableCell><strong>Address</strong></TableCell>
              <TableCell><strong>City</strong></TableCell>
              <TableCell><strong>State</strong></TableCell>
              <TableCell><strong>Zip</strong></TableCell>
              <TableCell><strong>Route</strong></TableCell>
              <TableCell><strong>Net</strong></TableCell>
              <TableCell><strong>Old Code</strong></TableCell>
              <TableCell align="center"><strong>Edit</strong></TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {customers.map((c) => (
              <TableRow key={c.customerID} hover>
                <TableCell>{c.customerID}</TableCell>
                <TableCell><Typography color="primary" fontWeight="bold">{c.priceGroupCode || '-'}</Typography></TableCell>
                <TableCell sx={{ fontWeight: 'bold' }}>{c.companyName}</TableCell>
                <TableCell>{c.contactName}</TableCell>
                <TableCell>{c.email}</TableCell>
                <TableCell>{c.phone}</TableCell>
                <TableCell>{c.addressLine1}</TableCell>
                <TableCell>{c.city}</TableCell>
                <TableCell>{c.state}</TableCell>
                <TableCell>{c.zipCode}</TableCell>
                <TableCell>{c.routeID}</TableCell>
                <TableCell>{c.netCode}</TableCell>
                <TableCell>{c.oldCode}</TableCell>
                <TableCell align="center">
                  <IconButton color="primary" onClick={() => handleOpen(c)}>
                    <Edit />
                  </IconButton>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      {/* ADD / EDIT DIALOG (ORDERED BY CSV) */}
      <Dialog open={openDialog} onClose={() => setOpenDialog(false)} maxWidth="lg" fullWidth>
        <DialogTitle>{formData.customerID ? 'Edit Customer' : 'Add New Customer'}</DialogTitle>
        <DialogContent>
          {!formData.customerID && (
            <Tabs value={tab} onChange={(e,v) => setTab(v)} sx={{ mb: 2 }}>
              <Tab label="Manual Entry" />
              <Tab label="CSV Import" />
            </Tabs>
          )}

          {tab === 0 ? (
            <Box sx={{ mt: 1 }}>
              <Grid container spacing={2}>
                <Grid item xs={3}>
                  <TextField fullWidth label="Price Code" value={formData.priceGroupCode} onChange={(e) => setFormData({...formData, priceGroupCode: e.target.value})} />
                </Grid>
                <Grid item xs={5}>
                  <TextField fullWidth label="Company Name" value={formData.companyName} onChange={(e) => setFormData({...formData, companyName: e.target.value})} />
                </Grid>
                <Grid item xs={4}>
                  <TextField fullWidth label="Contact Name" value={formData.contactName} onChange={(e) => setFormData({...formData, contactName: e.target.value})} />
                </Grid>

                <Grid item xs={6}>
                  <TextField fullWidth label="Email" value={formData.email} onChange={(e) => setFormData({...formData, email: e.target.value})} />
                </Grid>
                <Grid item xs={6}>
                  <TextField fullWidth label="Phone" value={formData.phone} onChange={(e) => setFormData({...formData, phone: e.target.value})} />
                </Grid>

                <Grid item xs={12}>
                  <TextField fullWidth label="Address Line 1" value={formData.addressLine1} onChange={(e) => setFormData({...formData, addressLine1: e.target.value})} />
                </Grid>
                
                <Grid item xs={4}>
                  <TextField fullWidth label="City" value={formData.city} onChange={(e) => setFormData({...formData, city: e.target.value})} />
                </Grid>
                <Grid item xs={4}>
                  <TextField fullWidth label="State" value={formData.state} onChange={(e) => setFormData({...formData, state: e.target.value})} />
                </Grid>
                <Grid item xs={4}>
                  <TextField fullWidth label="Zip Code" value={formData.zipCode} onChange={(e) => setFormData({...formData, zipCode: e.target.value})} />
                </Grid>

                <Grid item xs={4}>
                  <TextField fullWidth label="Route ID" value={formData.routeID} onChange={(e) => setFormData({...formData, routeID: e.target.value})} />
                </Grid>
                <Grid item xs={4}>
                  <TextField fullWidth label="Net Code" value={formData.netCode} onChange={(e) => setFormData({...formData, netCode: e.target.value})} />
                </Grid>
                <Grid item xs={4}>
                  <TextField fullWidth label="Old Code" value={formData.oldCode} onChange={(e) => setFormData({...formData, oldCode: e.target.value})} />
                </Grid>
              </Grid>
            </Box>
          ) : (
            <Box sx={{ textAlign: 'center', p: 4 }}>
              <Typography gutterBottom>Upload CSV with columns matching database fields</Typography>
              <Button variant="outlined" component="label" startIcon={<CloudUpload />} sx={{ my: 2 }}>
                Select File
                <input type="file" hidden accept=".csv" onChange={(e) => setCsvFile(e.target.files[0])} />
              </Button>
              {csvFile && <Typography color="primary">{csvFile.name}</Typography>}
              <Button variant="contained" fullWidth color="success" onClick={handleCsvUpload} disabled={!csvFile} sx={{ mt: 2 }}>Upload & Import</Button>
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
          {tab === 0 && <Button variant="contained" onClick={handleSave}>Save</Button>}
        </DialogActions>
      </Dialog>
    </Box>
  );
}