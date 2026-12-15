import {
    createContext,
    useCallback,
    useContext,
    useEffect,
    useMemo,
    useRef,
    useState,
    type ReactNode,
} from 'react';
import {
    fetchCurrentUser,
    loginWithPassword,
    refreshAuthTokens,
    registerUser,
    type AuthUser,
    type RegisterPayload,
} from '../../api/auth.js';
import { setAuthInterceptor } from '../../api/client.js';
import { loadFromStorage, saveToStorage } from '../lib/storage.js';

interface StoredTokens {
    accessToken: string;
    refreshToken: string;
}

interface AuthContextValue {
    user: AuthUser | null;
    isAuthenticated: boolean;
    isLibrarian: boolean;
    isReady: boolean;
    login: (email: string, password: string) => Promise<void>;
    register: (payload: RegisterPayload) => Promise<void>;
    logout: () => void;
}

const STORAGE_KEY_TOKENS = 'booknest_jwt_tokens_v1';

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
    const [tokens, setTokens] = useState<StoredTokens | null>(() =>
        loadFromStorage<StoredTokens | null>(STORAGE_KEY_TOKENS, null)
    );
    const [user, setUser] = useState<AuthUser | null>(null);
    const [isReady, setIsReady] = useState<boolean>(() => tokens === null);

    const tokensRef = useRef<StoredTokens | null>(tokens);
    useEffect(() => {
        tokensRef.current = tokens;
    }, [tokens]);

    const persistTokens = useCallback((next: StoredTokens | null) => {
        tokensRef.current = next;
        setTokens(next);
        saveToStorage(STORAGE_KEY_TOKENS, next);
    }, []);

    const logout = useCallback(() => {
        persistTokens(null);
        setUser(null);
        setIsReady(true);
    }, [persistTokens]);

    const refreshAccessToken = useCallback(async (): Promise<string | null> => {
        const current = tokensRef.current;
        if (!current?.refreshToken) return null;
        try {
            const pair = await refreshAuthTokens(current.refreshToken);
            persistTokens({
                accessToken: pair.access_token,
                refreshToken: pair.refresh_token,
            });
            return pair.access_token;
        } catch {
            return null;
        }
    }, [persistTokens]);

    useEffect(() => {
        setAuthInterceptor({
            getAccessToken: () => tokensRef.current?.accessToken ?? null,
            refreshAccessToken,
            onUnauthorized: () => {
                logout();
                if (window.location.pathname !== '/login') {
                    const intended = `${window.location.pathname}${window.location.search}`;
                    window.location.assign(`/login?next=${encodeURIComponent(intended)}`);
                }
            },
        });
        return () => setAuthInterceptor(null);
    }, [refreshAccessToken, logout]);

    // Восстановление сессии при загрузке приложения через GET /api/v1/auth/me
    useEffect(() => {
        if (!tokensRef.current?.accessToken) {
            return;
        }
        const controller = new AbortController();
        fetchCurrentUser(controller.signal)
            .then((me) => {
                setUser(me);
                setIsReady(true);
            })
            .catch((err: unknown) => {
                if (err instanceof Error && err.name === 'AbortError') return;
                persistTokens(null);
                setUser(null);
                setIsReady(true);
            });
        return () => controller.abort();
    }, [persistTokens]);

    const login = useCallback(
        async (email: string, password: string) => {
            const pair = await loginWithPassword(email, password);
            persistTokens({
                accessToken: pair.access_token,
                refreshToken: pair.refresh_token,
            });
            const me = await fetchCurrentUser();
            setUser(me);
            setIsReady(true);
        },
        [persistTokens]
    );

    const register = useCallback(
        async (payload: RegisterPayload) => {
            await registerUser(payload);
            await login(payload.email, payload.password);
        },
        [login]
    );

    const value = useMemo<AuthContextValue>(
        () => ({
            user,
            isAuthenticated: user !== null,
            isLibrarian: user?.role === 'librarian',
            isReady,
            login,
            register,
            logout,
        }),
        [user, isReady, login, register, logout]
    );

    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
    const ctx = useContext(AuthContext);
    if (!ctx) throw new Error('useAuth должен использоваться внутри AuthProvider');
    return ctx;
}
