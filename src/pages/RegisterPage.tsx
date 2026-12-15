import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { ApiError } from '../api/client.js';
import { useAuth } from '../shared/context/AuthContext.js';
import { Button } from '../shared/ui/Button.js';
import { FormField } from '../shared/ui/FormField.js';

const registerSchema = z.object({
    full_name: z.string().trim().min(2, 'Укажите имя (минимум 2 символа)').max(120),
    email: z.string().trim().email('Введите корректный адрес электронной почты'),
    password: z
        .string()
        .min(8, 'Пароль должен содержать минимум 8 символов')
        .refine(
            (v) => /[a-zA-Zа-яА-ЯёЁ]/.test(v) && /\d/.test(v),
            'Пароль должен содержать буквы и цифры'
        ),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
    const { isAuthenticated, register: registerAccount } = useAuth();
    const navigate = useNavigate();
    const [formError, setFormError] = useState<string | null>(null);

    const {
        register,
        handleSubmit,
        setError,
        formState: { errors, isSubmitting },
    } = useForm<RegisterFormValues>({
        resolver: zodResolver(registerSchema),
        defaultValues: { full_name: '', email: '', password: '' },
        mode: 'onTouched',
    });

    if (isAuthenticated) {
        return <Navigate to="/books" replace />;
    }

    const onSubmit = async (values: RegisterFormValues) => {
        setFormError(null);
        try {
            await registerAccount(values);
            navigate('/books', { replace: true });
        } catch (err: unknown) {
            if (err instanceof ApiError) {
                if (err.fieldErrors.email) {
                    setError('email', { type: 'server', message: err.fieldErrors.email });
                } else if (err.fieldErrors.password) {
                    setError('password', { type: 'server', message: err.fieldErrors.password });
                } else {
                    setFormError(err.message);
                }
            } else {
                setFormError('Не удалось зарегистрироваться. Попробуйте ещё раз.');
            }
        }
    };

    return (
        <>
            <h1>Регистрация читателя</h1>
            <form
                noValidate
                className="book-form content-card"
                aria-busy={isSubmitting}
                onSubmit={(event) => void handleSubmit(onSubmit)(event)}
            >
                {formError && (
                    <div className="form-error" role="alert">
                        {formError}
                    </div>
                )}

                <FormField id="reg-name" label="Полное имя" error={errors.full_name?.message}>
                    {(control) => (
                        <input
                            type="text"
                            autoComplete="name"
                            className="form-control"
                            {...control}
                            {...register('full_name')}
                        />
                    )}
                </FormField>

                <FormField id="reg-email" label="E-mail" error={errors.email?.message}>
                    {(control) => (
                        <input
                            type="email"
                            autoComplete="email"
                            className="form-control"
                            {...control}
                            {...register('email')}
                        />
                    )}
                </FormField>

                <FormField
                    id="reg-password"
                    label="Пароль"
                    hint="Минимум 8 символов, буквы и цифры"
                    error={errors.password?.message}
                >
                    {(control) => (
                        <input
                            type="password"
                            autoComplete="new-password"
                            className="form-control"
                            {...control}
                            {...register('password')}
                        />
                    )}
                </FormField>

                <div className="book-details-actions">
                    <Button type="submit" variant="primary" disabled={isSubmitting}>
                        {isSubmitting ? 'Создаём аккаунт...' : 'Зарегистрироваться'}
                    </Button>
                    <Link className="btn btn-secondary" to="/login">
                        Уже есть аккаунт
                    </Link>
                </div>
            </form>
        </>
    );
}
