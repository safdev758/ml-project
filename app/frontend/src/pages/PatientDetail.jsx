import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Button, Card, Group, Menu, Modal, Stack, Text, Timeline, Title } from '@mantine/core';
import { api, DRUG_NAMES, fmtDate, topSubtype } from '../api';
import { MarkBadge, PageHeader, SubtypeSwatch } from '../components';
import { SUBTYPE_COLORS, SUBTYPE_NAMES } from '../theme';
import { PatientForm } from './Patients';

export default function PatientDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const [p, setP] = useState(null);
  const [edit, setEdit] = useState(false);
  const [confirm, setConfirm] = useState(null);
  const load = () => api.get(`/api/patients/${id}`).then(setP);
  useEffect(() => { load(); }, [id]);
  if (!p) return null;

  const archive = async () => { await api.patch(`/api/patients/${p.id}`, { code: p.code, sex: p.sex, birth_year: p.birth_year, archived: !p.archived }); load(); };
  const doDelete = async () => {
    const { kind, target } = confirm;
    if (kind === 'patient') { await api.del(`/api/patients/${p.id}`); nav('/patients'); return; }
    if (kind === 'visit') await api.del(`/api/visits/${target.id}`);
    if (kind === 'treatment') await api.del(`/api/treatments/${target.treatment.id}`);
    if (kind === 'mark') await api.del(`/api/feedback/${target.feedback.id}`);
    setConfirm(null);
    load();
  };

  return (
    <>
      <PageHeader title={p.code} sub={`${p.sex === 1 ? 'Man' : 'Woman'}, ${new Date().getFullYear() - p.birth_year}, ${p.n_visits} visit${p.n_visits === 1 ? '' : 's'}${p.archived ? ', archived' : ''}`}
        right={
          <Group>
            <Button variant="default" onClick={() => setEdit(true)}>Edit patient</Button>
            <Menu position="bottom-end">
              <Menu.Target><Button variant="default">More</Button></Menu.Target>
              <Menu.Dropdown>
                <Menu.Item onClick={archive}>{p.archived ? 'Restore patient' : 'Archive patient'}</Menu.Item>
                <Menu.Item color="poppy.7" onClick={() => setConfirm({ kind: 'patient' })}>Delete patient and all visits</Menu.Item>
              </Menu.Dropdown>
            </Menu>
            <Button component={Link} to={`/visit/new?patient=${p.id}`}>New visit</Button>
          </Group>
        } />
      <Card className="surface">
        {p.visits.length === 0 && <Text c="dimmed">No visits yet. Start one with New visit.</Text>}
        <Timeline bulletSize={14} lineWidth={2} color="cedar">
          {p.visits.map((v) => {
            const top = topSubtype(v.subtype_probs);
            return (
              <Timeline.Item key={v.id} title={<Group gap="sm"><Text fw={700}>{fmtDate(v.date)}</Text><MarkBadge feedback={v.treatment ? v.feedback : null} />{!v.treatment && <Text size="sm" c="dimmed">no treatment saved</Text>}</Group>}>
                <Stack gap={6} mt={6} mb="lg">
                  <Group gap={8}><SubtypeSwatch color={SUBTYPE_COLORS[top]} /><Text fw={700}>{top}</Text><Text c="dimmed" size="sm">{SUBTYPE_NAMES[top]}, {Math.round(v.subtype_probs[top] * 100)}%</Text></Group>
                  <Text size="sm">HbA1c {v.inputs.hba1c ?? '–'}%, BMI {v.inputs.bmi ?? '–'}, eGFR {v.features?.egfr ? Math.round(v.features.egfr) : '–'}</Text>
                  {v.treatment && <Text size="sm">Given: <b>{DRUG_NAMES[v.treatment.drug]}</b>
                    {v.treatment.accepted && ' (suggested)'}
                    {!v.treatment.accepted && v.recommendation?.suggested && `, suggestion was ${DRUG_NAMES[v.recommendation.suggested]}`}
                    {v.treatment.note ? `. Note: ${v.treatment.note}` : ''}
                  </Text>}
                  {v.feedback?.comment && <Text size="sm" c="dimmed">Review comment: {v.feedback.comment}</Text>}
                  <Group gap="xs">
                    {v.feedback && <Button size="xs" variant="subtle" color="gray" onClick={() => setConfirm({ kind: 'mark', target: v })}>Remove mark</Button>}
                    {v.treatment && !v.feedback && <Button size="xs" variant="subtle" color="gray" onClick={() => setConfirm({ kind: 'treatment', target: v })}>Remove treatment</Button>}
                    <Button size="xs" variant="subtle" color="poppy.7" onClick={() => setConfirm({ kind: 'visit', target: v })}>Delete visit</Button>
                  </Group>
                </Stack>
              </Timeline.Item>
            );
          })}
        </Timeline>
      </Card>
      <PatientForm opened={edit} onClose={() => setEdit(false)} initial={p} onSaved={load} />
      <Modal opened={!!confirm} onClose={() => setConfirm(null)} title="Delete for good?" centered>
        <Stack>
          <Text>{confirm?.kind === 'patient' ? 'This deletes the patient, every visit, treatment and mark.' : confirm?.kind === 'visit' ? 'This deletes the visit with its treatment and mark.' : confirm?.kind === 'treatment' ? 'This deletes the saved treatment for this visit.' : 'This removes the mark. The treatment goes back to Reviews.'}</Text>
          <Group justify="flex-end"><Button variant="default" onClick={() => setConfirm(null)}>Cancel</Button><Button color="poppy.7" onClick={doDelete}>Delete</Button></Group>
        </Stack>
      </Modal>
    </>
  );
}
