import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Card, Group, Modal, NumberInput, SegmentedControl, Select, Stack, Table, Text, TextInput } from '@mantine/core';
import { api, fmtDate } from '../api';
import { PageHeader, SubtypeSwatch } from '../components';
import { SUBTYPE_COLORS } from '../theme';

export function PatientForm({ opened, onClose, initial, onSaved, doctor }) {
  const [f, setF] = useState({ code: '', sex: '2', birth_year: 1970 });
  useEffect(() => {
    if (opened) setF(initial ? { code: initial.code, sex: String(initial.sex), birth_year: initial.birth_year } : { code: '', sex: '2', birth_year: 1970 });
  }, [opened, initial]);
  const save = async () => {
    const body = { code: f.code.trim(), sex: Number(f.sex), birth_year: Number(f.birth_year), archived: initial?.archived ?? false, created_by: doctor?.id };
    const p = initial ? await api.patch(`/api/patients/${initial.id}`, body) : await api.post('/api/patients', body);
    onSaved(p);
    onClose();
  };
  return (
    <Modal opened={opened} onClose={onClose} title={initial ? 'Edit patient' : 'Add patient'} centered>
      <Stack>
        <TextInput label="Patient code" description="No names: use your file number" required value={f.code} onChange={(e) => setF({ ...f, code: e.currentTarget.value })} />
        <Select label="Sex" data={[{ value: '2', label: 'Woman' }, { value: '1', label: 'Man' }]} value={f.sex} onChange={(v) => setF({ ...f, sex: v })} allowDeselect={false} />
        <NumberInput label="Birth year" min={1900} max={new Date().getFullYear()} value={f.birth_year} onChange={(v) => setF({ ...f, birth_year: v })} />
        <Button onClick={save} disabled={!f.code.trim()}>{initial ? 'Save patient' : 'Add patient'}</Button>
      </Stack>
    </Modal>
  );
}

export default function Patients({ doctor }) {
  const [rows, setRows] = useState([]);
  const [archived, setArchived] = useState('active');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const load = () => api.get(`/api/patients?archived=${archived === 'archived'}`).then(setRows);
  useEffect(() => { load(); }, [archived]);
  const shown = rows.filter((r) => r.code.toLowerCase().includes(q.toLowerCase()));
  const year = new Date().getFullYear();
  return (
    <>
      <PageHeader title="Patients" sub="Every patient you follow, with their latest subtype."
        right={<Button size="md" onClick={() => setOpen(true)}>Add patient</Button>} />
      <Group mb="md" wrap="wrap">
        <TextInput placeholder="Search by code" value={q} onChange={(e) => setQ(e.currentTarget.value)} w={260} aria-label="Search patients" />
        <SegmentedControl value={archived} onChange={setArchived} data={[{ value: 'active', label: 'Active' }, { value: 'archived', label: 'Archived' }]} />
      </Group>
      <Card className="surface" p={0}>
        <Table.ScrollContainer minWidth={640}>
          <Table verticalSpacing="sm" horizontalSpacing="lg">
            <Table.Thead><Table.Tr><Table.Th>Code</Table.Th><Table.Th>Sex</Table.Th><Table.Th>Age</Table.Th><Table.Th>Latest subtype</Table.Th><Table.Th>Visits</Table.Th><Table.Th>Last visit</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {shown.map((p) => (
                <Table.Tr key={p.id} className="row-click" onClick={() => nav(`/patients/${p.id}`)}>
                  <Table.Td fw={700} c="cedar.8">{p.code}</Table.Td>
                  <Table.Td>{p.sex === 1 ? 'Man' : 'Woman'}</Table.Td>
                  <Table.Td className="num">{year - p.birth_year}</Table.Td>
                  <Table.Td>{p.last_subtype ? <Group gap={8}><SubtypeSwatch color={SUBTYPE_COLORS[p.last_subtype]} /><Text fw={700}>{p.last_subtype}</Text></Group> : <Text c="dimmed">No visit yet</Text>}</Table.Td>
                  <Table.Td className="num">{p.n_visits}</Table.Td>
                  <Table.Td>{fmtDate(p.last_visit)}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {!shown.length && <Text p="xl" c="dimmed">{q ? 'No patient matches this code.' : 'No patients yet. Add your first patient to start a visit.'}</Text>}
      </Card>
      <PatientForm opened={open} onClose={() => setOpen(false)} doctor={doctor} onSaved={(p) => nav(`/patients/${p.id}`)} />
    </>
  );
}
