import { useState } from "react";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import type { Candidate, Job } from "@/lib/types";
import { useOpenCandidate } from "@/lib/useOpenCandidate";
import { Button, Drawer, ErrorBanner, Input, Label, Select } from "@/components/ui";

interface NewCandidateProps {
  jobs: Job[];
  onClose: () => void;
}

export default function NewCandidate({ jobs, onClose }: NewCandidateProps) {
  const user = useCurrentUser();
  const openCandidate = useOpenCandidate();
  const myJobs = jobs.filter((j) => j.status === "open" && (j.recruiter === user.id || j.hiring_manager === user.id));
  const [form, setForm] = useState({
    full_name: "", email: "", phone: "", job: myJobs[0]?.id.toString() ?? "", notice_period_days: "", expected_ctc_lpa: "",
    current_company: "", location: "", skills: "",
  });
  const [error, setError] = useState<ApiError | null>(null);
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const c = await api<Candidate>("/api/candidates/", {
        body: {
          ...form,
          job: Number(form.job),
          notice_period_days: form.notice_period_days === "" ? null : Number(form.notice_period_days),
          expected_ctc_lpa: form.expected_ctc_lpa === "" ? null : form.expected_ctc_lpa,
        },
      });
      notifyDataChanged();
      onClose();
      openCandidate(c.id);
    } catch (e) {
      setError(e as ApiError);
    } finally {
      setSaving(false);
    }
  }

  const field = (key: keyof typeof form, label: string, type = "text", required = false) => (
    <div>
      <Label htmlFor={`new-${key}`}>{label}</Label>
      <Input id={`new-${key}`} type={type} required={required} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
      {error?.fields?.[key] && <p className="mt-1 text-xs text-rose-700">{error.fields[key][0]}</p>}
    </div>
  );

  return (
    <Drawer open onClose={onClose} width="max-w-md" title={<h2 className="text-base font-semibold">New candidate</h2>}
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button variant="primary" form="new-candidate" type="submit" loading={saving} disabled={!myJobs.length}>Add candidate</Button>
        </div>
      }>
      <form id="new-candidate" className="space-y-3 p-5" onSubmit={(e) => { e.preventDefault(); save(); }}>
        {error && !error.fields && <ErrorBanner message={error.message} />}
        {!myJobs.length && <ErrorBanner message="You are not assigned to any open job, so you cannot add candidates." />}
        {field("full_name", "Full name", "text", true)}
        {field("email", "Email", "email", true)}
        <div>
          <Label htmlFor="new-job">Job</Label>
          <Select id="new-job" value={form.job} onChange={(e) => setForm({ ...form, job: e.target.value })}>
            {myJobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
          </Select>
        </div>
        <div className="grid grid-cols-2 gap-3">
          {field("phone", "Phone")}
          {field("notice_period_days", "Notice (days)", "number")}
          {field("expected_ctc_lpa", "Expected CTC (LPA)", "number")}
          {field("location", "Location")}
        </div>
        {field("current_company", "Current company")}
        {field("skills", "Skills (comma separated)")}
      </form>
    </Drawer>
  );
}
