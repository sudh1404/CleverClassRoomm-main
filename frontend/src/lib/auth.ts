export const AUTH_STORAGE_KEY = "asc_auth_user";
export const STUDENT_ID_STORAGE_KEY = "asc_student_id";

export type AuthRole = "student" | "teacher" | "admin" | "user";

export interface AuthUser {
  id: string;
  email: string;
  role: AuthRole;
  name?: string;
  picture?: string | null;
  /** Signed session token from the backend, sent with every request. */
  token: string;
}

export function saveAuthUser(user: AuthUser): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(user));

  if (user.role === "student") {
    window.localStorage.setItem(STUDENT_ID_STORAGE_KEY, user.id);
  }
}

export function getAuthUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
  if (!raw) return null;

  try {
    const user = JSON.parse(raw) as AuthUser;
    // Sessions saved before sign-in tokens existed can't be used any more: sign in again once.
    if (!user?.token) {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
      return null;
    }
    return user;
  } catch {
    return null;
  }
}

/** Save the user from a sign-in reply (email, Google or sign-up). */
export function saveSession(data: {
  token: string;
  id: string;
  email: string;
  role: string;
  name?: string;
  picture?: string | null;
}): AuthUser {
  const user: AuthUser = {
    id: String(data.id),
    email: String(data.email),
    role: (data.role || "user") as AuthRole,
    name: data.name || "",
    picture: data.picture || null,
    token: data.token,
  };
  saveAuthUser(user);
  return user;
}

export function clearAuthUser(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event("cc-signed-out"));
  window.localStorage.removeItem(AUTH_STORAGE_KEY);
  window.localStorage.removeItem(STUDENT_ID_STORAGE_KEY);
}

export function hasRole(
  requiredRole: "student" | "teacher",
  role?: AuthRole,
): boolean {
  if (!role) return false;
  if (requiredRole === "teacher") return role === "teacher" || role === "admin";
  return role === "student";
}

/** Teacher accounts create classes; student accounts join them. Accounts made before this
 *  choice existed have role "user" and pick once. */
export function isTeacherAccount(user: AuthUser | null): boolean {
  return !!user && (user.role === "teacher" || user.role === "admin");
}

export function needsRoleChoice(user: AuthUser | null): boolean {
  return !!user && user.role !== "teacher" && user.role !== "student" && user.role !== "admin";
}

export function updateAuthRole(role: "teacher" | "student"): void {
  const user = getAuthUser();
  if (user) saveAuthUser({ ...user, role });
}
