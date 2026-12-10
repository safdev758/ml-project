import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Box, Button, Card, Group, Modal, Progress, SegmentedControl, SegmentedControl as SC, Stack, Table, Text, Textarea } from '@mantine/core';
import { api, DRUG_NAMES, fmtDate, topSubtype } from '../api';
import { MarkBadge, PageHeader, SubtypeSwatch } from '../components';
import { SUBTYPE_COLORS } from '../theme';

const Check = () => <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>;
const Cross = () => <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round"><path d="M6 6l12 12M18 6L6 18" /></svg>;

export default function Reviews({ doctor, today, onChange }) {
  const [tab, setTab] = useState('waiting');
  const [rows, setRows] = useState([]);
  const [edit, setEdit] = useState(null);
  const load = () => api.get(`/api/reviews?status=${tab}`).then(setRows);
  useEffect(() => { load(); }, [tab]);

  const mark = async (v, reward, comment = '') => {
    await api.post('/api/feedback', { treatment_id: v.treatment.id, reward, comment, reviewed_by: doctor.id });
    load();
    onChange?.();
  };
  const undo = async (v) => { await api.del(`/api/feedback/${v.feedback.id}`); load(); onChange?.(); };

  const n = today?.new_marks ?? 0, min = today?.min_new_marks ?? 20;
  return (
    <>
      <PageHeader title="Reviews" sub="Was the treatment right? Mark it once you've seen how the patient responded."
        right={<SegmentedControl value={tab} onChange={setTab} data={[{ value: 'waiting', label: `Waiting (${today?.waiting ?? 0})` }, { value: 'marked', label: 'Marked' }]} />} />
      <Group className="review-progress" p="lg" mb={24} wrap="wrap" gap="xl">
        <Stack gap={4} style={{ flex: '1 1 300px' }}>
          <Text ff="heading" fw={600} fz={19}>The next session needs {min} new marks</Text>
          <Text size="sm" c="dimmed">{n} so far. Below {min}, the session is skipped and the current policy stays active.</Text>
        </Stack>
        <Stack gap={6} style={{ flex: '1 1 220px', maxWidth: 320 }}>
          <Progress value={Math.min(100, (n / min) * 100)} size="sm" aria-label="Marks toward the minimum" />
          <Text size="sm" c="dimmed" className="num">{n} of {min}</Text>
        </Stack>
      </Group>
      <Card className="surface" p={0}>
        <Table.ScrollContainer minWidth={980}>
          <Table verticalSpacing="sm" horizontalSpacing="lg">
            <Table.Thead><Table.Tr><Table.Th>Patient</Table.Th><Table.Th>Visit</Table.Th><Table.Th>Subtype</Table.Th><Table.Th>Drug given</Table.Th><Table.Th>Suggestion</Table.Th>
              <Table.Th ta="right">{tab === 'waiting' ? 'Waiting' : 'Marked'}</Table.Th><Table.Th>Your mark</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {rows.map((v) => {
                const s = topSubtype(v.subtype_probs);
                return (
                  <Table.Tr key={v.id}>
                    <Table.Td><Text component={Link} to={`/patients/${v.patient_id}`} fw={700} c="cedar.8">{v.patient_code}</Text></Table.Td>
                    <Table.Td className="num">{fmtDate(v.date)}</Table.Td>
                    <Table.Td><Group gap={8} wrap="nowrap"><SubtypeSwatch color={SUBTYPE_COLORS[s]} /><Text fw={700}>{s}</Text></Group></Table.Td>
                    <Table.Td>{DRUG_NAMES[v.treatment.drug]}</Table.Td>
                    <Table.Td><Text size="sm" c={!v.recommendation?.suggested || v.treatment.accepted ? 'dimmed' : 'resin.7'}>
                      {v.recommendation?.suggested
                        ? (v.treatment.accepted ? 'Accepted' : `Overridden (was ${DRUG_NAMES[v.recommendation.suggested]})`)
                        : 'No recommendation'}
                    </Text></Table.Td>
                    <Table.Td ta="right" className="num">{tab === 'waiting' ? `${v.days_waiting} days` : fmtDate(v.feedback?.reviewed_at)}</Table.Td>
                    <Table.Td>
                      {tab === 'waiting' ? (
                        <Group gap={8} wrap="nowrap">
                          <Button variant="outline" color="fern.8" leftSection={<Check />} onClick={() => mark(v, 1)}>Correct</Button>
                          <Button variant="outline" color="poppy.7" leftSection={<Cross />} onClick={() => mark(v, 0)}>Wrong</Button>
                          <Button variant="subtle" color="stream.7" onClick={() => setEdit({ v, reward: null, comment: '' })}>With comment</Button>
                        </Group>
                      ) : (
                        <Group gap={8} wrap="nowrap">
                          <MarkBadge feedback={v.feedback} />
                          <Button variant="subtle" color="stream.7" size="compact-sm" onClick={() => setEdit({ v, reward: v.feedback.reward, comment: v.feedback.comment })}>Change</Button>
                          <Button variant="subtle" color="gray" size="compact-sm" onClick={() => undo(v)}>Undo</Button>
                        </Group>
                      )}
                    </Table.Td>
                  </Table.Tr>
                );
              })}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {!rows.length && <Text p="xl" c="dimmed">{tab === 'waiting' ? 'Nothing waiting. Treatments you save at a visit show up here.' : 'No marks yet.'}</Text>}
      </Card>
      <Text size="sm" c="dimmed" mt="md">A mark can be changed or removed any time. Changes made after a session count in the next one.</Text>

      <Modal opened={!!edit} onClose={() => setEdit(null)} title="Your mark" centered>
        {edit && (
          <Stack>
            <Text size="sm">{edit.v.patient_code}, {DRUG_NAMES[edit.v.treatment.drug]}, visit of {fmtDate(edit.v.date)}</Text>
            <SC value={edit.reward == null ? '' : String(edit.reward)} onChange={(r) => setEdit({ ...edit, reward: Number(r) })}
              data={[{ value: '1', label: 'Correct' }, { value: '0', label: 'Wrong' }]} />
            <Textarea label="Comment (optional)" value={edit.comment} onChange={(e) => setEdit({ ...edit, comment: e.currentTarget.value })} autosize minRows={3} />
            <Box><Button disabled={edit.reward == null} onClick={async () => { await mark(edit.v, edit.reward, edit.comment); setEdit(null); }}>Save mark</Button></Box>
          </Stack>
        )}
      </Modal>
    </>
  );
}
