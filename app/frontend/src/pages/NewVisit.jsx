import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Box, Button, Card, Checkbox, Group, NumberInput, Radio, Select, SimpleGrid, Stack, Text, Textarea, Title } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { api, DRUGS, DRUG_NAMES, topSubtype } from '../api';
import { PageHeader } from '../components';
import { SUBTYPE_NAMES, SUBTYPE_ON_DARK } from '../theme';

const FIELDS = [
  ['age_dx', 'Age at diagnosis', 0, 100],
  ['bmi', 'BMI', 12, 80],
  ['hba1c', 'HbA1c (%)', 3, 20],
  ['glucose', 'Fasting glucose (mg/dL)', 40, 600],
  ['insulin_lab', 'Fasting insulin (µU/mL)', 0, 600],
  ['tg', 'Triglycerides (mg/dL)', 20, 3000],
  ['hdl', 'HDL (mg/dL)', 5, 150],
  ['waist', 'Waist (cm)', 40, 200],
  ['creatinine', 'Creatinine (mg/dL)', 0.2, 15],
];
const EMPTY = Object.fromEntries(FIELDS.map(([k]) => [k, '']));

function SubtypeHero({ visit }) {
  const probs = visit.subtype_probs;
  const order = Object.entries(probs).sort((a, b) => b[1] - a[1]);
  const top = order[0][0];
  return (
    <Box className="hero">
      <Group justify="space-between" align="flex-end" wrap="wrap" gap="md" style={{ position: 'relative' }}>
        <Stack gap={4}>
          <Text c="#B9D3BF" size="sm">Most likely subtype</Text>
          <Text ff="heading" fw={700} fz={44} lh={1} style={{ letterSpacing: '-0.03em' }}>{top}</Text>
          <Text c="#DDE9DF" size="lg">{SUBTYPE_NAMES[top]}</Text>
        </Stack>
        <Text maw={300} size="sm" c="#B9D3BF">A profile from weak rules and semi-supervised learning, not a diagnosis.</Text>
      </Group>
      <Group gap={3} mt={22} h={18} wrap="nowrap" style={{ borderRadius: 999, overflow: 'hidden', position: 'relative' }}
        role="img" aria-label={order.map(([s, p]) => `${s} ${Math.round(p * 100)} percent`).join(', ')}>
        {order.map(([s, p]) => <Box key={s} h="100%" style={{ flex: Math.max(p, 0.005), background: SUBTYPE_ON_DARK[s] }} />)}
      </Group>
      <SimpleGrid cols={{ base: 2, md: 4 }} spacing="sm" mt={22} style={{ position: 'relative' }}>
        {order.map(([s, p]) => {
          const st = visit.stability?.[s];
          const stable = st >= 0.6;
          return (
            <Box key={s} className="tile" style={stable ? undefined : { outline: '1px dashed #E5D29C', outlineOffset: -1 }}>
              <Group gap={8}><span style={{ width: 10, height: 10, borderRadius: 3, background: SUBTYPE_ON_DARK[s] }} /><Text fw={700}>{s}</Text>
                <Text ml="auto" ff="heading" fw={600} fz={22} className="num">{Math.round(p * 100)}%</Text></Group>
              <Text size="sm" mt={6} c={stable ? '#C6E3A6' : '#EFE2BC'}>{st == null ? '' : stable ? `Stable in ${Math.round(st * 100)}% of reruns` : `Unstable, ${Math.round(st * 100)}%: read as a profile`}</Text>
            </Box>
          );
        })}
      </SimpleGrid>
    </Box>
  );
}

function Suggestions({ rec }) {
  const rows = DRUGS.map((d, i) => ({ d, ...rec.scores[d], allowed: rec.allowed[i] === 1 }))
    .sort((a, b) => (b.allowed - a.allowed) || (b.mean - a.mean));
  return (
    <Box>
      {rows.map((r, i) => {
        const sug = r.d === rec.suggested;
        if (!r.allowed) {
          return (
            <Group key={r.d} px={20} py={14} style={{ borderTop: '1px solid #E2E8DE' }} c="#6A6F68" wrap="nowrap">
              <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#A8382A" strokeWidth="2" strokeLinecap="round"><circle cx="12" cy="12" r="9" /><path d="M6 18L18 6" /></svg>
              <Text fw={700} td="line-through" w={180}>{DRUG_NAMES[r.d]}</Text>
              <Text size="sm" c="poppy.8">Not offered: {rec.masked?.[r.d] || 'safety rule'}</Text>
            </Group>
          );
        }
        const lo = Math.max(0, r.mean - r.width), hi = Math.min(1, r.mean + r.width);
        return (
          <Box key={r.d} px={20} py={14} bg={sug ? '#EEF5E6' : undefined} style={{ borderTop: '1px solid #E2E8DE', display: 'grid', gridTemplateColumns: '28px minmax(0,1.5fr) minmax(0,2fr) 64px', gap: 16, alignItems: 'center' }}>
            <Text ff="heading" fw={700} c={sug ? 'cedar.8' : 'dimmed'}>{i + 1}</Text>
            <Stack gap={0}><Text fw={700}>{DRUG_NAMES[r.d]}</Text>{sug && <Text size="sm" fw={700} c="fern.8">Suggested</Text>}</Stack>
            <Box pos="relative" h={10} bg="#DCE5D6" style={{ borderRadius: 999 }}>
              <Box pos="absolute" left={0} h="100%" w={`${r.mean * 100}%`} bg={sug ? 'cedar.8' : 'fern.6'} style={{ borderRadius: 999 }} />
              <Box pos="absolute" top={-4} h={18} left={`${lo * 100}%`} w={`${(hi - lo) * 100}%`} style={{ borderLeft: `2px solid ${sug ? '#1D4433' : '#5E8A4A'}`, borderRight: `2px solid ${sug ? '#1D4433' : '#5E8A4A'}` }} />
            </Box>
            <Text ta="right" fw={sug ? 700 : 400} className="num">{r.mean.toFixed(2)}</Text>
          </Box>
        );
      })}
    </Box>
  );
}

export default function NewVisit({ doctor, onSaved }) {
  const [params] = useSearchParams();
  const initialPatient = params.get('patient');
  return <VisitForm key={initialPatient} initialPatient={initialPatient} doctor={doctor} onSaved={onSaved} />;
}

function VisitForm({ initialPatient, doctor, onSaved }) {
  const nav = useNavigate();
  const [patients, setPatients] = useState([]);
  const [pid, setPid] = useState(initialPatient);
  const [loadingHistory, setLoadingHistory] = useState(!!initialPatient);
  const [vals, setVals] = useState(EMPTY);
  const [onInsulin, setOnInsulin] = useState(false);
  const [visit, setVisit] = useState(null);
  const [choice, setChoice] = useState('suggested');
  const [other, setOther] = useState(null);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => { api.get('/api/patients').then(setPatients); }, []);
  useEffect(() => {
    if (!pid) return;
    let current = true;
    api.get(`/api/patients/${pid}`)
      .then((p) => {
        const last = p.visits[0];
        if (!current || !last) return;
        setVals(Object.fromEntries(FIELDS.map(([k]) => [k, last.inputs[k] ?? ''])));
        setOnInsulin(!!last.inputs.on_insulin);
      })
      .catch(() => {})
      .finally(() => { if (current) setLoadingHistory(false); });
    return () => { current = false; };
  }, [pid]);

  const selectPatient = (id) => {
    if (id === pid) return;
    setPid(id);
    setLoadingHistory(!!id);
    setVals(EMPTY);
    setOnInsulin(false);
    setVisit(null);
    setChoice('suggested');
    setOther(null);
    setNote('');
  };

  const hasMeasurement = FIELDS.some(([key]) => key !== 'age_dx' && vals[key] !== '');
  const inputs = () => ({ ...Object.fromEntries(FIELDS.map(([k]) => [k, vals[k] === '' ? null : Number(vals[k])])), on_insulin: onInsulin ? 1 : 0 });
  const result = async () => {
    setBusy(true);
    try {
      const body = { patient_id: Number(pid), doctor_id: doctor.id, inputs: inputs() };
      setVisit(visit ? await api.patch(`/api/visits/${visit.id}`, body) : await api.post('/api/visits', body));
      setChoice('suggested');
      setOther(null);
    } catch {
      // The API client displays the validation error.
    } finally { setBusy(false); }
  };
  const save = async () => {
    const drug = choice === 'suggested' ? visit.recommendation.suggested : other;
    setSaving(true);
    try {
      await api.post('/api/treatments', { visit_id: visit.id, drug, note });
      notifications.show({ color: 'fern.8', title: 'Visit saved', message: `${DRUG_NAMES[drug]} recorded. Mark it later in Reviews.` });
      onSaved?.();
      nav(`/patients/${pid}`);
    } catch {
      // The API client displays the save error.
    } finally { setSaving(false); }
  };

  const p = patients.find((x) => String(x.id) === String(pid));
  const rec = visit?.recommendation;
  const allowedOthers = rec ? DRUGS.filter((d, i) => rec.allowed[i] === 1 && d !== rec.suggested) : [];

  return (
    <>
      <PageHeader title="New visit" sub={p ? `Patient ${p.code}, ${p.sex === 1 ? 'man' : 'woman'}, ${new Date().getFullYear() - p.birth_year}` : 'Pick the patient, enter the fasting labs, then read the result.'} />
      <Group align="flex-start" gap={24} wrap="wrap">
        <Card className="surface" w={{ base: '100%', md: 400 }} style={{ flex: '1 1 340px', maxWidth: 420 }}>
          <Stack gap="md">
            <Select label="Patient" searchable placeholder="Search by code" data={patients.map((x) => ({ value: String(x.id), label: x.code }))}
              value={pid} onChange={selectPatient} disabled={busy || saving} nothingFoundMessage="No patient with this code" />
            <Title order={3} fz={20} mt="xs">Lab values</Title>
            <SimpleGrid cols={2} spacing="sm">
              {FIELDS.map(([k, label, min, max]) => (
                <NumberInput key={k} label={label} min={min} max={max} decimalScale={2} hideControls value={vals[k]}
                  disabled={loadingHistory || busy || saving} onChange={(v) => setVals({ ...vals, [k]: v })} classNames={{ input: 'num' }} />
              ))}
              <NumberInput label="eGFR, calculated" readOnly value={visit?.features?.egfr ? Math.round(visit.features.egfr) : ''} placeholder="after result"
                styles={{ input: { background: '#F1E3D2', borderColor: '#D9B48A' } }} />
            </SimpleGrid>
            <Checkbox label="Injects insulin" checked={onInsulin} disabled={loadingHistory || busy || saving}
              onChange={(e) => setOnInsulin(e.currentTarget.checked)} />
            <Button size="md" onClick={result} loading={busy} disabled={!pid || loadingHistory || !hasMeasurement || saving}>
              {visit ? 'Update result' : 'Show result'}
            </Button>
            {!pid && <Text size="sm" c="dimmed">Pick a patient first. New patient? Add them in Patients.</Text>}
            {pid && !loadingHistory && !hasMeasurement && <Text size="sm" c="dimmed">Enter at least one lab value or body measurement.</Text>}
          </Stack>
        </Card>

        <Stack gap={24} style={{ flex: '999 1 520px', minWidth: 0 }}>
          {!visit && (
            <Card className="surface" p={40}>
              <Text c="dimmed" maw={460}>The subtype and the ranked drug classes appear here. Empty fields are filled in from similar patients; insulin users get no HOMA values.</Text>
            </Card>
          )}
          {visit && <SubtypeHero visit={visit} />}
          {rec && (
            <Card className="surface" p={0}>
              <Group justify="space-between" px={20} pt={22} pb={16} wrap="wrap" gap={6}>
                <Title order={3} fz={20}>{rec.suggested ? 'Suggested drug classes' : 'No recommendation available'}</Title>
                <Text size="sm" c="dimmed">
                  {rec.suggested ? `Chance a doctor marks it correct, with uncertainty. Policy v${rec.policy_version}.`
                    : 'The current safety rules or drug availability settings exclude every class.'}
                </Text>
              </Group>
              <Suggestions rec={rec} />
              {rec.suggested ? <Stack p={20} gap={14} bg="#F4F7F1" style={{ borderTop: '1px solid #D5DDD0' }}>
                <Title order={4} fz={17}>Your decision</Title>
                <Radio.Group value={choice} onChange={setChoice}>
                  <Group grow wrap="wrap">
                    <Radio.Card value="suggested" p="md" radius="md" bg="white"><Group wrap="nowrap"><Radio.Indicator /><Text fw={700}>Give {DRUG_NAMES[rec.suggested]}, as suggested</Text></Group></Radio.Card>
                    <Radio.Card value="other" p="md" radius="md" bg="white"><Group wrap="nowrap"><Radio.Indicator /><Text>Give something else</Text></Group></Radio.Card>
                  </Group>
                </Radio.Group>
                {choice === 'other' && <Select label="Drug class given" data={allowedOthers.map((d) => ({ value: d, label: DRUG_NAMES[d] }))} value={other} onChange={setOther} />}
                <Textarea label="Note for your future review (optional)" placeholder="Dose, reason, what to watch at follow-up" value={note} onChange={(e) => setNote(e.currentTarget.value)} autosize minRows={2} />
                <Group justify="space-between" wrap="wrap">
                  <Text size="sm" c="dimmed">Decision support only. You choose the treatment; you mark it later in Reviews.</Text>
                  <Button size="md" onClick={save} loading={saving} disabled={busy || (choice === 'other' && !other)}>Save visit</Button>
                </Group>
              </Stack> : <Group p="lg" justify="space-between">
                <Text size="sm" c="dimmed">The visit result is recorded in the patient history.</Text>
                <Button variant="default" onClick={() => nav(`/patients/${pid}`)}>Return to patient</Button>
              </Group>}
            </Card>
          )}
        </Stack>
      </Group>
    </>
  );
}
