/**
 * Settings: account summary plus the single, app-wide animation preference.
 *
 * The preference lives in MotionProvider, is persisted to localStorage and is
 * mirrored to <html data-motion>. The OS reduced-motion request always wins, so
 * the control explains when it is being overridden.
 */
import { useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"
import { useMotion } from "../context/motionContext"
import Button from "../components/ui/Button"
import Card from "../components/ui/Card"
import PageShell from "../components/ui/PageShell"
import Switch from "../components/ui/Switch"
import { MOTION_OFF, MOTION_ON, MOTION_SYSTEM } from "../services/motionService"
import { roleLabel } from "../utils/authRouting"

const OPTIONS = [
  { value: MOTION_SYSTEM, label: "Match system", hint: "Follow your device's reduced-motion setting." },
  { value: MOTION_ON, label: "Animations on", hint: "Enable entrance and hover motion." },
  { value: MOTION_OFF, label: "Animations off", hint: "Keep the interface still; loading feedback stays visible." },
]

function Settings() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { preference, setPreference, animationsEnabled, systemReducedMotion } = useMotion()

  async function handleSignOut() {
    try { await logout() } catch (error) { window.alert(error.message || "Sign out failed. Please try again."); return }
    navigate("/login", { replace: true })
  }

  return (
    <PageShell
      width="3xl"
      eyebrow="Settings"
      title="Your workspace settings"
      description="Control how CareerMatch AI behaves for your account on this device."
    >
      <div className="space-y-5">
        <Card className="p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <h2 className="text-base font-semibold text-ink-950">Account</h2>
              <p className="mt-1 truncate text-sm text-ink-600">{user?.email}</p>
            </div>
            <span className="rounded-full border border-ink-200 bg-ink-50 px-2.5 py-1 text-xs font-medium text-ink-700">
              {roleLabel(user?.role)}
            </span>
          </div>
          <dl className="mt-5 grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-ink-500">Name</dt>
              <dd className="mt-1 text-sm font-medium text-ink-900">{user?.name || "Not provided"}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-ink-500">Role</dt>
              <dd className="mt-1 text-sm font-medium text-ink-900">{roleLabel(user?.role)}</dd>
            </div>
          </dl>
        </Card>

        <Card className="p-5 sm:p-6">
          <h2 className="text-base font-semibold text-ink-950">Appearance</h2>
          <p className="mt-1 text-sm text-ink-600">
            Motion is used for feedback: cards settling in, dialogs opening, panels expanding.
          </p>

          <div className="mt-5">
            <Switch
              label="Interface animations"
              description="Turn off decorative motion across the whole app."
              checked={animationsEnabled}
              onChange={(next) => setPreference(next ? MOTION_ON : MOTION_OFF)}
            />
          </div>

          <fieldset className="mt-5">
            <legend className="text-sm font-medium text-ink-900">Motion preference</legend>
            <div className="mt-2 space-y-2">
              {OPTIONS.map((option) => (
                <label
                  key={option.value}
                  className="flex cursor-pointer items-start gap-3 rounded-(--radius-control) border border-ink-200 px-4 py-3 transition-colors hover:border-ink-300 hover:bg-ink-50 has-[:checked]:border-brand-300 has-[:checked]:bg-brand-50"
                >
                  <input
                    type="radio"
                    name="motion-preference"
                    value={option.value}
                    checked={preference === option.value}
                    onChange={() => setPreference(option.value)}
                    className="mt-0.5 h-4 w-4 accent-brand-600"
                  />
                  <span className="min-w-0">
                    <span className="block text-sm font-medium text-ink-900">{option.label}</span>
                    <span className="mt-0.5 block text-xs text-ink-600">{option.hint}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          {systemReducedMotion && (
            <p
              role="status"
              className="mt-4 rounded-(--radius-control) border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
            >
              Your device requests reduced motion, so animations stay off regardless of this
              setting. Loading indicators keep moving so status stays visible.
            </p>
          )}
        </Card>

        <Card className="p-5 sm:p-6">
          <h2 className="text-base font-semibold text-ink-950">Session</h2>
          <p className="mt-1 text-sm text-ink-600">
            Signing out clears this browser&apos;s session and returns you to the sign-in screen.
          </p>
          <Button variant="secondary" className="mt-4" onClick={handleSignOut}>
            Sign out
          </Button>
        </Card>
      </div>
    </PageShell>
  )
}

export default Settings
