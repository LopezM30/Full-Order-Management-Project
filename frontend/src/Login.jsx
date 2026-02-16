import React, { useState } from 'react';
import axios from 'axios';
import { 
  Box, Paper, Typography, TextField, Button, Alert, Container, Avatar 
} from '@mui/material';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';

export default function Login() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      // Send credentials to backend
      await axios.post('http://localhost:5000/login', 
        { username, password }, 
        { withCredentials: true } // IMPORTANT: This saves the cookie!
      );
      // Reload page to trigger App.jsx to check /me again
      window.location.reload();
    } catch (err) {
      setError('Invalid Username or Password');
    }
  };

  return (
    <Container component="main" maxWidth="xs">
      <Box sx={{ marginTop: 8, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
        
        <Avatar sx={{ m: 1, bgcolor: 'secondary.main' }}>
          <LockOutlinedIcon />
        </Avatar>
        
        <Typography component="h1" variant="h5" sx={{ color: 'white' }}>
          Sign In - Tackle Shop
        </Typography>

        <Box component="form" onSubmit={handleLogin} sx={{ mt: 1 }}>
          {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
          
          <TextField
            margin="normal" required fullWidth autoFocus
            label="Username"
            value={username} onChange={(e) => setUsername(e.target.value)}
            sx={{ '& .MuiOutlinedInput-input': { color: 'white' } }}
          />
          <TextField
            margin="normal" required fullWidth
            label="Password" type="password"
            value={password} onChange={(e) => setPassword(e.target.value)}
            sx={{ '& .MuiOutlinedInput-input': { color: 'white' } }}
          />
          
          <Button type="submit" fullWidth variant="contained" sx={{ mt: 3, mb: 2 }}>
            Sign In
          </Button>
        </Box>
      </Box>
    </Container>
  );
}