import { http } from './client'
import type {
  ChangePasswordRequest,
  Consent,
  ConsentUpdateRequest,
  DeleteAccountRequest,
  ForgotPasswordRequest,
  ForgotPasswordResponse,
  Health,
  LoginRequest,
  RegisterRequest,
  ResetPasswordRequest,
  TokenResponse,
  UpdateMeRequest,
  User,
} from './types'

export const register = (body: RegisterRequest) => http.post<TokenResponse>('/auth/register', body).then((r) => r.data)
export const login = (body: LoginRequest) => http.post<TokenResponse>('/auth/login', body).then((r) => r.data)
export const getMe = () => http.get<User>('/auth/me').then((r) => r.data)
export const getHealth = () => http.get<Health>('/health').then((r) => r.data)

export const updateMe = (body: UpdateMeRequest) => http.patch<User>('/auth/me', body).then((r) => r.data)
export const changePassword = (body: ChangePasswordRequest) => http.post<TokenResponse>('/auth/change-password', body).then((r) => r.data)
export const forgotPassword = (body: ForgotPasswordRequest) => http.post<ForgotPasswordResponse>('/auth/forgot-password', body).then((r) => r.data)
export const resetPassword = (body: ResetPasswordRequest) => http.post<{ message: string }>('/auth/reset-password', body).then((r) => r.data)
/** Revokes every token the user currently holds (see docs/ai-agents.md's logout trade-off note). */
export const logout = () => http.post<void>('/auth/logout').then(() => undefined)
export const deleteAccount = (body: DeleteAccountRequest) => http.delete<void>('/auth/me', { data: body }).then(() => undefined)
export const getConsent = () => http.get<Consent>('/auth/me/consent').then((r) => r.data)
export const updateConsent = (body: ConsentUpdateRequest) => http.put<Consent>('/auth/me/consent', body).then((r) => r.data)
