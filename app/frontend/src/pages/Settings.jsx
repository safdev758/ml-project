import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Badge, Button, Card, Group, Modal, NumberInput, Select, Stack, Switch, Table, Tabs, Text, TextInput } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { api, DRUG_NAMES, fmtTime } from '../api';
import { PageHeader } from '../components';

function Doctors() {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(null);
  const [del, setDel] = useState(null);
  const load = () => api.get('/api/doctors').then(setRows);
  useEffect(() => { load(); }, []);
  const save = async () => {
    const body = { name: form.name, email: form.email, role: form.role, active: form.active };
    if (form.id) await api.patch(`/api/doctors/${form.id}`, body); else await api.post('/api/doctors', body);
    setForm(null); load();
  };
  return (
    <Card className="surface" p={0}>
      <Group justify="space-between" p="lg"><Text c="dimmed">People who can sign in. Admins can change settings.</Text>
        <Button onClick={() => setForm({ name: '', email: '', role: 'doctor', active: true })}>Add doctor</Button></Group>
      <Table.ScrollContainer minWidth={620}>
        <Table horizontalSpacing="lg" verticalSpacing="sm">
          <Table.Thead><Table.Tr><Table.Th>Name</Table.Th><Table.Th>Email</Table.Th><Table.Th>Role</Table.Th><Table.Th>Status</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>{rows.map((d) => (
            <Table.Tr key={d.id}><Table.Td fw={700}>{d.name}</Table.Td><Table.Td>{d.email}</Table.Td><Table.Td>{d.role}</Table.Td>
              <Table.Td>{d.active ? <Badge color="fern.1" c="fern.9">Active</Badge> : <Badge color="gray.2" c="gray.7">Disabled</Badge>}</Table.Td>
              <Table.Td ta="right"><Group gap={4} justify="flex-end"><Button size="compact-sm" variant="default" onClick={() => setForm(d)}>Edit</Button>
                <Button size="compact-sm" variant="subtle" color="poppy.7" onClick={() => setDel(d)}>Delete</Button></Group></Table.Td></Table.Tr>))}</Table.Tbody>
        </Table>
      </Table.ScrollContainer>
      <Modal opened={!!form} onClose={() => setForm(null)} title={form?.id ? 'Edit doctor' : 'Add doctor'} centered>
        {form && <Stack>
          <TextInput label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.currentTarget.value })} />
          <TextInput label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.currentTarget.value })} />
          <Select label="Role" data={[{ value: 'doctor', label: 'Doctor' }, { value: 'admin', label: 'Admin' }]} value={form.role} onChange={(v) => setForm({ ...form, role: v })} allowDeselect={false} />
          <Switch label="Can sign in" checked={form.active} onChange={(e) => setForm({ ...form, active: e.currentTarget.checked })} />
          <Button onClick={save} disabled={!form.name || !form.email}>Save doctor</Button></Stack>}
      </Modal>
      <Modal opened={!!del} onClose={() => setDel(null)} title="Delete this doctor?" centered>
        <Stack><Text>{del?.name} won't be able to sign in. Their past visits and marks stay. To keep them, disable instead.</Text>
          <Group justify="flex-end"><Button variant="default" onClick={() => setDel(null)}>Cancel</Button>
            <Button color="poppy.7" onClick={async () => { await api.del(`/api/doctors/${del.id}`); setDel(null); load(); }}>Delete</Button></Group></Stack>
      </Modal>
    </Card>
  );
}

function DrugClasses() {
  const [rows, setRows] = useState([]);
  const load = () => api.get('/api/drug-classes').then(setRows);
  useEffect(() => { load(); }, []);
  const save = async (d, patch) => { await api.patch(`/api/drug-classes/${d.id}`, { name: d.name, active: d.active, ...patch }); load(); };
  return (
    <Card className="surface" p={0}>
      <Text c="dimmed" p="lg">The 7 classes the policy can suggest. Rename them, or hide one so it's never suggested. New classes need retraining, so they can't be added here.</Text>
      <Table.ScrollContainer minWidth={520}>
        <Table horizontalSpacing="lg" verticalSpacing="sm">
          <Table.Thead><Table.Tr><Table.Th>Name shown</Table.Th><Table.Th>Model key</Table.Th><Table.Th>Can be suggested</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>{rows.map((d) => (
            <Table.Tr key={d.id}>
              <Table.Td><TextInput defaultValue={d.name} aria-label={`Name for ${d.key}`} onBlur={(e) => e.currentTarget.value !== d.name && save(d, { name: e.currentTarget.value })} /></Table.Td>
              <Table.Td><Text c="dimmed">{d.key}</Text></Table.Td>
              <Table.Td><Switch checked={d.active} onChange={(e) => save(d, { active: e.currentTarget.checked })} aria-label={`Allow ${d.name}`} /></Table.Td>
            </Table.Tr>))}</Table.Tbody>
        </Table>
      </Table.ScrollContainer>
    </Card>
  );
}

function Rules() {
  const [data, setData] = useState({ rules: [], features: [], ops: [] });
  const [form, setForm] = useState(null);
  const load = () => api.get('/api/safety-rules').then(setData);
  useEffect(() => { load(); }, []);
  const save = async () => {
    const body = { drug: form.drug, feature: form.feature, op: form.op, value: Number(form.value), message: form.message, active: form.active };
    if (form.id) await api.patch(`/api/safety-rules/${form.id}`, body); else await api.post('/api/safety-rules', body);
    setForm(null); load();
  };
  return (
    <Card className="surface" p={0}>
      <Group justify="space-between" p="lg" wrap="wrap"><Text c="dimmed" maw={640}>Applied before the policy ranks anything: a matching rule removes that drug for the patient. Prototype rules; have a doctor check them.</Text>
        <Button onClick={() => setForm({ drug: 'metformin', feature: 'egfr', op: '<', value: 30, message: '', active: true })}>Add rule</Button></Group>
      <Table.ScrollContainer minWidth={860}>
        <Table horizontalSpacing="lg" verticalSpacing="sm">
          <Table.Thead><Table.Tr><Table.Th>Drug</Table.Th><Table.Th>Condition</Table.Th><Table.Th>Message shown</Table.Th><Table.Th>Active</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>{data.rules.map((r) => (
            <Table.Tr key={r.id}><Table.Td fw={700}>{DRUG_NAMES[r.drug]}</Table.Td><Table.Td className="num">{r.feature} {r.op} {r.value}</Table.Td><Table.Td>{r.message}</Table.Td>
              <Table.Td><Switch checked={r.active} onChange={async (e) => { await api.patch(`/api/safety-rules/${r.id}`, { ...r, active: e.currentTarget.checked }); load(); }} aria-label="Rule active" /></Table.Td>
              <Table.Td ta="right"><Group gap={4} justify="flex-end"><Button size="compact-sm" variant="default" onClick={() => setForm(r)}>Edit</Button>
                <Button size="compact-sm" variant="subtle" color="poppy.7" onClick={async () => { await api.del(`/api/safety-rules/${r.id}`); load(); }}>Delete</Button></Group></Table.Td></Table.Tr>))}</Table.Tbody>
        </Table>
      </Table.ScrollContainer>
      <Modal opened={!!form} onClose={() => setForm(null)} title={form?.id ? 'Edit rule' : 'Add rule'} centered>
        {form && <Stack>
          <Select label="Drug class" data={Object.entries(DRUG_NAMES).map(([value, label]) => ({ value, label }))} value={form.drug} onChange={(v) => setForm({ ...form, drug: v })} allowDeselect={false} />
          <Group grow><Select label="Value" data={data.features} value={form.feature} onChange={(v) => setForm({ ...form, feature: v })} allowDeselect={false} />
            <Select label="Operator" data={data.ops} value={form.op} onChange={(v) => setForm({ ...form, op: v })} allowDeselect={false} />
            <NumberInput label="Threshold" value={form.value} onChange={(v) => setForm({ ...form, value: v })} decimalScale={2} /></Group>
          <TextInput label="Message shown to the doctor" placeholder="eGFR under 30" value={form.message} onChange={(e) => setForm({ ...form, message: e.currentTarget.value })} />
          <Switch label="Active" checked={form.active} onChange={(e) => setForm({ ...form, active: e.currentTarget.checked })} />
          <Button onClick={save} disabled={!form.message}>Save rule</Button></Stack>}
      </Modal>
    </Card>
  );
}

function Schedule() {
  const [s, setS] = useState(null);
  useEffect(() => { api.get('/api/settings').then(setS); }, []);
  if (!s) return null;
  const save = async () => {
    setS(await api.patch('/api/settings', { schedule_hour: s.schedule_hour, schedule_minute: s.schedule_minute, min_new_marks: s.min_new_marks, min_per_action: s.min_per_action }));
    notifications.show({ color: 'cedar.8', title: 'Schedule saved', message: 'The next session follows the new time.' });
  };
  return (
    <Card className="surface">
      <Stack maw={520}>
        <Text c="dimmed">When the offline training session runs, and how much new feedback it needs.</Text>
        <Group grow><NumberInput label="Hour (0 to 23)" min={0} max={23} value={Number(s.schedule_hour)} onChange={(v) => setS({ ...s, schedule_hour: v })} />
          <NumberInput label="Minute" min={0} max={59} value={Number(s.schedule_minute)} onChange={(v) => setS({ ...s, schedule_minute: v })} /></Group>
        <NumberInput label="Minimum new marks to train" description="Below this, the session is skipped" min={1} value={Number(s.min_new_marks)} onChange={(v) => setS({ ...s, min_new_marks: v })} />
        <NumberInput label="Minimum marked visits per drug class" description="Safety gate: below this for any allowed class, the current policy is kept" min={0} value={Number(s.min_per_action)} onChange={(v) => setS({ ...s, min_per_action: v })} />
        <Text size="sm">Next run: <b>{s.next_run ? fmtTime(s.next_run) : 'not scheduled'}</b></Text>
        <Button onClick={save} w="fit-content">Save schedule</Button>
      </Stack>
    </Card>
  );
}

export default function Settings() {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') || 'doctors';
  return (
    <>
      <PageHeader title="Settings" sub="Everything the app stores can be changed here." />
      <Tabs value={tab} onChange={(t) => setParams({ tab: t })} keepMounted={false}>
        <Tabs.List mb="lg"><Tabs.Tab value="doctors">Doctors</Tabs.Tab><Tabs.Tab value="drugs">Drug classes</Tabs.Tab><Tabs.Tab value="rules">Safety rules</Tabs.Tab><Tabs.Tab value="schedule">Training schedule</Tabs.Tab></Tabs.List>
        <Tabs.Panel value="doctors"><Doctors /></Tabs.Panel>
        <Tabs.Panel value="drugs"><DrugClasses /></Tabs.Panel>
        <Tabs.Panel value="rules"><Rules /></Tabs.Panel>
        <Tabs.Panel value="schedule"><Schedule /></Tabs.Panel>
      </Tabs>
    </>
  );
}
