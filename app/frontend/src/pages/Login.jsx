import { useState } from 'react';
import { Box, Button, Center, Paper, Stack, Text, TextInput, Title } from '@mantine/core';
import { api } from '../api';
import { Contours, Logo } from '../components';

export default function Login({ onLogin }) {
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { onLogin(await api.post('/api/auth/login', { email })); } catch { /* shown */ } finally { setBusy(false); }
  };
  return (
    <Center mih="100vh" bg="cedar.9" style={{ position: 'relative', overflow: 'hidden' }}>
      <Contours style={{ left: '55%', top: -120, opacity: 0.7 }} />
      <Paper component="form" onSubmit={submit} p={36} radius="lg" w={420} maw="92vw" style={{ position: 'relative' }}>
        <Stack gap="lg">
          <Box bg="cedar.9" p="sm" style={{ borderRadius: 10, alignSelf: 'flex-start' }}><Logo /></Box>
          <Title order={2} ff="heading">Sign in</Title>
          <TextInput label="Work email" type="email" required value={email} onChange={(e) => setEmail(e.currentTarget.value)} size="md" />
          <Button type="submit" size="md" loading={busy}>Sign in</Button>
          <Text size="sm" c="dimmed">First start: sign in with admin@sucedre.local, then add your team in Settings. Prototype: no passwords.</Text>
        </Stack>
      </Paper>
    </Center>
  );
}
