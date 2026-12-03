import { CognitoUserPool, CognitoUser, AuthenticationDetails, CognitoUserAttribute, CognitoUserSession } from "amazon-cognito-identity-js";

const pool = () => new CognitoUserPool({
  UserPoolId: process.env.NEXT_PUBLIC_USER_POOL_ID!, ClientId: process.env.NEXT_PUBLIC_USER_POOL_CLIENT_ID! });
const user = (email: string) => new CognitoUser({ Username: email, Pool: pool() });
const wrap = <T,>(f: (ok: (v: T) => void, err: (e: Error) => void) => void) => new Promise<T>((res, rej) => f(res, rej));

export const signUp = (email: string, password: string, role: "STUDENT" | "FACULTY") =>
  wrap<void>((ok, err) => pool().signUp(email, password,
    [new CognitoUserAttribute({ Name: "email", Value: email }), new CognitoUserAttribute({ Name: "custom:requested_role", Value: role })],
    [], (e) => (e ? err(e) : ok())));
export const confirm = (email: string, code: string) => wrap<void>((ok, err) => user(email).confirmRegistration(code, true, (e) => (e ? err(e) : ok())));
export const resend = (email: string) => wrap<void>((ok, err) => user(email).resendConfirmationCode((e) => (e ? err(e) : ok())));
export const signIn = (email: string, password: string) => wrap<CognitoUserSession>((ok, err) =>
  user(email).authenticateUser(new AuthenticationDetails({ Username: email, Password: password }),
    { onSuccess: ok, onFailure: err, newPasswordRequired: () => err(new Error("Password change required")) }));
export const forgot = (email: string) => wrap<void>((ok, err) => user(email).forgotPassword({ onSuccess: () => ok(), onFailure: err }));
export const resetPassword = (email: string, code: string, pw: string) => wrap<void>((ok, err) =>
  user(email).confirmPassword(code, pw, { onSuccess: () => ok(), onFailure: err }));
export const signOut = () => { pool().getCurrentUser()?.signOut(); };
export const getToken = () => new Promise<string | null>((res) => {
  const u = pool().getCurrentUser();
  if (!u) return res(null);
  u.getSession((e: Error | null, s: CognitoUserSession | null) => res(!e && s?.isValid() ? s.getIdToken().getJwtToken() : null));
});
