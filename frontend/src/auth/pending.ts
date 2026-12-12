// Login-flow state kept in sessionStorage between /login -> /otp -> /register.

export interface PendingOtp {
  phone: string // 8801XXXXXXXXX
  request_id: string
  expires_in: number
  warning: null | 'non_banglalink'
  sent_at: number // epoch ms
}

export interface PendingSignup {
  phone: string
  signup_token: string
}

const OTP_KEY = 'panipala.pendingOtp'
const SIGNUP_KEY = 'panipala.pendingSignup'

function read<T>(key: string): T | null {
  try {
    const raw = sessionStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : null
  } catch {
    return null
  }
}

export const pendingOtp = {
  get: () => read<PendingOtp>(OTP_KEY),
  set: (v: PendingOtp) => sessionStorage.setItem(OTP_KEY, JSON.stringify(v)),
  clear: () => sessionStorage.removeItem(OTP_KEY),
}

export const pendingSignup = {
  get: () => read<PendingSignup>(SIGNUP_KEY),
  set: (v: PendingSignup) => sessionStorage.setItem(SIGNUP_KEY, JSON.stringify(v)),
  clear: () => sessionStorage.removeItem(SIGNUP_KEY),
}
