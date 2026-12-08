// A verified code can pass between routes within the current tab render only.
let pending: { token: string; code: string } | undefined

export function rememberActivation(token: string, code: string) {
  pending = { token, code }
}

export function activationFor(token: string) {
  return pending?.token === token ? pending.code : ''
}

export function clearActivation() {
  pending = undefined
}
