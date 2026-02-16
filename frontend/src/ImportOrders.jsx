import React, { useState } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, Button, Alert, Stack, CircularProgress, Divider, 
  Select, MenuItem, FormControl, InputLabel
} from '@mui/material';
import { CloudUpload, InsertDriveFile, DeleteForever } from '@mui/icons-material';

const API_URL = 'http://localhost:5000';

export default function ImportOrders() {
  const [files, setFiles] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [customerCode, setCustomerCode] = useState('AUTO'); // ✅ Default to Auto

  const handleFileChange = (e) => {
    setFiles(e.target.files);
    setResult(null);
  };

  const handleUpload = async () => {
    if (!files) return alert("Please select a file first!");

    setLoading(true);
    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append('files', files[i]);
    }
    // ✅ Send the selection to the backend
    formData.append('customer_code', customerCode);

    try {
      const res = await axios.post(`${API_URL}/upload_sps`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      if (res.data.status === 'success') {
        setResult({ type: 'success', msg: `✅ Successfully imported ${res.data.count} new orders!` });
      } else {
        setResult({ type: 'error', msg: `❌ Error: ${res.data.message}` });
      }
    } catch (err) {
      setResult({ type: 'error', msg: "❌ Network Error. Is Docker running?" });
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async () => {
    if (!window.confirm("⚠️ This will DELETE ALL orders and invoices. Are you sure?")) return;
    try {
      await axios.post(`${API_URL}/reset_database`);
      setResult({ type: 'success', msg: "Database wiped clean." });
    } catch (err) { alert("Error resetting DB"); }
  };

  return (
    <Box>
      <Paper sx={{ p: 4, textAlign: 'center', border: '2px dashed #1976d2', bgcolor: '#f5faff', mb: 4 }}>
        <CloudUpload sx={{ fontSize: 60, color: '#1976d2', mb: 2 }} />
        
        <Typography variant="h4" gutterBottom>Bulk Order Import</Typography>
        <Typography color="textSecondary" sx={{ mb: 3 }}>
          Select your SPS Commerce CSV files to generate orders automatically.
        </Typography>

        {/* ✅ RETAILER SELECTOR */}
        <Box sx={{ maxWidth: 400, mx: 'auto', mb: 3, textAlign: 'left' }}>
          <FormControl fullWidth>
            <InputLabel>Importing For...</InputLabel>
            <Select
              value={customerCode}
              label="Importing For..."
              onChange={(e) => setCustomerCode(e.target.value)}
              sx={{ bgcolor: 'white' }}
            >
              <MenuItem value="AUTO">✨ Auto-Detect (Default)</MenuItem>
              <Divider />
              <MenuItem value="BAS">🎣 Bass Pro Shops (BAS)</MenuItem>
              <MenuItem value="DSG">⚽ Dick's Sporting Goods (DSG)</MenuItem>
              <MenuItem value="TUR">🔫 Turner's Outdoorsman (TUR)</MenuItem>
              <Divider />
              <MenuItem value="REG">📦 Standard / Regular (No Custom Pricing)</MenuItem>
            </Select>
          </FormControl>
        </Box>

        <Stack direction="row" spacing={2} justifyContent="center" sx={{ mb: 3 }}>
          <Button variant="contained" component="label" startIcon={<InsertDriveFile />}>
            Select Files
            <input type="file" hidden multiple accept=".csv" onChange={handleFileChange} />
          </Button>
          
          <Button 
            variant="contained" 
            color="success" 
            onClick={handleUpload} 
            disabled={!files || loading}
          >
            {loading ? <CircularProgress size={24} color="inherit" /> : "Upload & Process"}
          </Button>
        </Stack>

        {files && <Typography variant="body2" sx={{ mb: 2 }}>Selected: {files.length} file(s)</Typography>}
        {result && <Alert severity={result.type} sx={{ mt: 2, display: 'inline-flex' }}>{result.msg}</Alert>}
      </Paper>

      {/* ⚠️ DANGER ZONE */}
      <Paper sx={{ p: 3, border: '1px solid #ef5350', bgcolor: '#ffebee' }}>
        <Typography variant="h6" color="error" gutterBottom sx={{ fontWeight: 'bold' }}>
          ⚠️ Testing Tools
        </Typography>
        <Button variant="contained" color="error" startIcon={<DeleteForever />} onClick={handleReset}>
          CLEAR ALL DATA
        </Button>
      </Paper>
    </Box>
  );
}