import { useState } from 'react';
import { Button, MantineProvider, Paper, Stack, Text, TextInput, Title } from '@mantine/core';
import { api } from '../api';
import { Logo } from '../components';
import { workspaceTheme } from '../theme';

export default function Login({ onLogin }) {
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { onLogin(await api.post('/api/auth/login', { email })); } catch { /* shown */ } finally { setBusy(false); }
  };
  return (
    <MantineProvider theme={workspaceTheme}>
      <div className="workspace login-page">
        <header className="workspace-masthead">
          <div className="workspace-width masthead-inner">
            <div className="masthead-brand"><Logo /></div>
          </div>
        </header>
        <main className="login-main">
          <Paper component="form" className="login-form" onSubmit={submit} withBorder>
            <Stack gap="lg">
              <Title order={1} className="page-title">Sign in</Title>
              <TextInput label="Work email" type="email" autoComplete="email" required value={email}
                onChange={(e) => setEmail(e.currentTarget.value)} size="md" />
              <Button type="submit" size="md" loading={busy}>Sign in</Button>
              <Text className="login-hint" size="sm" c="dimmed">
                On first launch, use <strong>admin@sucedre.local</strong>. You can add your team in Settings.
              </Text>
            </Stack>
          </Paper>
        </main>
      </div>
    </MantineProvider>
  );
}
