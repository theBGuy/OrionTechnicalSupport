import { ClockAlertIcon } from "lucide-react"
import { type FormEvent, useEffect, useRef, useState } from "react"

import { Alert, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card"
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { errorMessage, isAbortError, isUnauthorized, login } from "@/lib/api"

const DEMO_USERS = "alice.tech, bob.tech, carol.tech, erin.eng, admin"

type Failure = { kind: "credentials" } | { kind: "request"; message: string }

export function LoginView({
  expired,
  onSignedIn,
}: {
  expired: boolean
  // Resolves once the console has what it needs to render; a rejection is shown here.
  onSignedIn: () => Promise<void>
}) {
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState<Failure | null>(null)
  // The ref guards double submits within one render.
  const pendingRef = useRef(false)
  const usernameRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)
  const invalid = failure?.kind === "credentials"
  const canSubmit = username.trim() !== "" && password !== ""

  useEffect(() => {
    usernameRef.current?.focus()
  }, [])

  const signIn = async () => {
    try {
      await login(username.trim(), password)
    } catch (error) {
      if (isUnauthorized(error)) {
        setFailure({ kind: "credentials" })
        passwordRef.current?.focus()
        passwordRef.current?.select()
      } else {
        setFailure({ kind: "request", message: errorMessage(error) })
      }
      return
    }
    try {
      await onSignedIn()
    } catch (error) {
      if (!isAbortError(error)) {
        setFailure({ kind: "request", message: errorMessage(error) })
      }
    }
  }

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!canSubmit || pendingRef.current) {
      return
    }
    pendingRef.current = true
    setPending(true)
    setFailure(null)
    signIn().finally(() => {
      pendingRef.current = false
      setPending(false)
    })
  }

  // Editing either field retracts the credential verdict it was given for.
  const clearInvalid = () => {
    if (invalid) {
      setFailure(null)
    }
  }

  return (
    <div className="flex min-h-svh items-center justify-center bg-background px-4 py-10">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <h1 className="flex items-baseline gap-1.5 font-heading text-base font-medium">
            Orion Support
            <span className="text-sm font-normal text-muted-foreground">console</span>
          </h1>
          <CardDescription>Sign in with your Orion account.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit}>
            <FieldGroup>
              {expired && (
                <Alert>
                  <ClockAlertIcon />
                  <AlertTitle>Session expired — sign in again</AlertTitle>
                </Alert>
              )}
              <Field data-invalid={invalid}>
                <FieldLabel htmlFor="login-username">Username</FieldLabel>
                <Input
                  ref={usernameRef}
                  id="login-username"
                  name="username"
                  autoComplete="username"
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  aria-invalid={invalid}
                  value={username}
                  onChange={(event) => {
                    setUsername(event.target.value)
                    clearInvalid()
                  }}
                />
              </Field>
              <Field data-invalid={invalid}>
                <FieldLabel htmlFor="login-password">Password</FieldLabel>
                <Input
                  ref={passwordRef}
                  id="login-password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  aria-invalid={invalid}
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value)
                    clearInvalid()
                  }}
                />
                {invalid && <FieldError>Invalid credentials</FieldError>}
              </Field>
              {failure?.kind === "request" && (
                <p role="alert" className="text-sm">
                  Could not sign in: {failure.message}
                </p>
              )}
              <Button type="submit" className="w-full" disabled={pending || !canSubmit}>
                {pending && <Spinner data-icon="inline-start" />}
                Sign in
              </Button>
              <p className="text-xs text-muted-foreground">Demo accounts: {DEMO_USERS}</p>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
