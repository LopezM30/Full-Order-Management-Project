import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  AppBar, Toolbar, Typography, Drawer, List, ListItem, ListItemButton, 
  ListItemIcon, ListItemText, Box, CssBaseline, Container, Button, CircularProgress
} from '@mui/material';

// ICONS
import { 
  ShoppingCart, Inventory, CheckCircle, Build, Receipt, CloudUpload, AttachMoney, Store, Logout
} from '@mui/icons-material';

// PAGES
import Login from './Login'; // ✅ Import the new Login page
import OrderWriter from './OrderWriter';
import Picking from './Picking';
import QC from './QC';
import Manufacturing from './Manufacturing';
import Invoices from './Invoices';
import ImportOrders from './ImportOrders';
import Products from './Products';
import Customers from './Customers';

// PERMISSION RULES
const ROLE_PERMISSIONS = {
  admin:   ['writer', 'picking', 'qc', 'mfg', 'invoices', 'import', 'products', 'customers'],
  coowner: ['writer', 'picking', 'qc', 'mfg', 'invoices', 'import', 'customers'], // No Products
  picker:  ['picking', 'qc', 'invoices'],
  writer:  ['writer', 'customers'],
  mfg:     ['mfg']
};

export default function App() {
  const [role, setRole] = useState(null);
  const [page, setPage] = useState('');
  const [loading, setLoading] = useState(true);

  // ✅ Fetch Role on Load
  useEffect(() => {
    axios.get('http://localhost:5000/me', { withCredentials: true })
      .then(res => {
        const userRole = res.data.role;
        setRole(userRole);
        
        // Set Default Page based on Role
        const allowed = ROLE_PERMISSIONS[userRole] || [];
        if (allowed.length > 0) setPage(allowed[0]);
      })
      .catch(() => {
        // ✅ FIX: Do NOT reload. Just stay logged out.
        setRole(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const handleLogout = async () => {
    await axios.post('http://localhost:5000/logout', {}, { withCredentials: true });
    window.location.reload();
  };

  const canAccess = (view) => {
    return role && ROLE_PERMISSIONS[role]?.includes(view);
  };

  if (loading) return <Box sx={{ display: 'flex', justifyContent: 'center', mt: 10 }}><CircularProgress /></Box>;

  // ✅ SHOW LOGIN PAGE IF NOT LOGGED IN
  if (!role) {
    return <Login />;
  }

  // ✅ SHOW DASHBOARD IF LOGGED IN
  return (
    <Box sx={{ display: 'flex' }}>
      <CssBaseline />
      <AppBar position="fixed" sx={{ zIndex: (theme) => theme.zIndex.drawer + 1 }}>
        <Toolbar sx={{ justifyContent: 'space-between' }}>
          <Typography variant="h6" noWrap component="div">
            🎣 Lead Masters | {role ? role.toUpperCase() : ''}
          </Typography>
          <Button color="inherit" startIcon={<Logout />} onClick={handleLogout}>
            Logout
          </Button>
        </Toolbar>
      </AppBar>

      <Drawer
        variant="permanent"
        sx={{ width: 240, flexShrink: 0, [`& .MuiDrawer-paper`]: { width: 240, boxSizing: 'border-box' } }}
      >
        <Toolbar />
        <Box sx={{ overflow: 'auto' }}>
          <List>
            {canAccess('writer') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'writer'} onClick={() => setPage('writer')}>
                  <ListItemIcon><ShoppingCart /></ListItemIcon><ListItemText primary="Order Writer" />
                </ListItemButton>
              </ListItem>
            )}
            
            {canAccess('picking') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'picking'} onClick={() => setPage('picking')}>
                  <ListItemIcon><Inventory /></ListItemIcon><ListItemText primary="Picking List" />
                </ListItemButton>
              </ListItem>
            )}

            {canAccess('qc') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'qc'} onClick={() => setPage('qc')}>
                  <ListItemIcon><CheckCircle /></ListItemIcon><ListItemText primary="Quality Control" />
                </ListItemButton>
              </ListItem>
            )}

            {canAccess('mfg') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'mfg'} onClick={() => setPage('mfg')}>
                  <ListItemIcon><Build /></ListItemIcon><ListItemText primary="Manufacturing" />
                </ListItemButton>
              </ListItem>
            )}

            {canAccess('invoices') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'invoices'} onClick={() => setPage('invoices')}>
                  <ListItemIcon><Receipt /></ListItemIcon><ListItemText primary="Invoices" />
                </ListItemButton>
              </ListItem>
            )}

            {canAccess('import') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'import'} onClick={() => setPage('import')}>
                  <ListItemIcon><CloudUpload /></ListItemIcon><ListItemText primary="Import Orders" />
                </ListItemButton>
              </ListItem>
            )}

            {canAccess('products') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'products'} onClick={() => setPage('products')}>
                  <ListItemIcon><AttachMoney /></ListItemIcon><ListItemText primary="Product Pricing" />
                </ListItemButton>
              </ListItem>
            )}

            {canAccess('customers') && (
              <ListItem disablePadding>
                <ListItemButton selected={page === 'customers'} onClick={() => setPage('customers')}>
                  <ListItemIcon><Store /></ListItemIcon><ListItemText primary="Store Manager" />
                </ListItemButton>
              </ListItem>
            )}
          </List>
        </Box>
      </Drawer>

      <Box component="main" sx={{ flexGrow: 1, p: 3 }}>
        <Toolbar />
        <Container maxWidth="lg">
          {page === 'writer' && canAccess('writer') && <OrderWriter />}
          {page === 'picking' && canAccess('picking') && <Picking />}
          {page === 'qc' && canAccess('qc') && <QC />}
          {page === 'mfg' && canAccess('mfg') && <Manufacturing />}
          {page === 'invoices' && canAccess('invoices') && <Invoices />}
          {page === 'import' && canAccess('import') && <ImportOrders />}
          {page === 'products' && canAccess('products') && <Products />}
          {page === 'customers' && canAccess('customers') && <Customers />}
        </Container>
      </Box>
    </Box>
  );
}