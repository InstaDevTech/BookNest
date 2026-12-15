import { ApiError } from '../../api/client.js';
import { Button } from './Button.js';

export interface ErrorBoxProps {
    error: ApiError | Error | null;
    onRetry: () => void;
    secondaryActionLabel?: string;
    onSecondaryAction?: () => void;
}

function resolveErrorMessage(error: ApiError | Error | null): {
    title: string;
    text: string;
    requestId: string | null;
} {
    if (!error) {
        return {
            title: 'Неизвестная ошибка',
            text: 'Произошла непредвиденная ошибка при обращении к серверу.',
            requestId: null,
        };
    }

    const status = error instanceof ApiError ? error.status : 0;
    const requestId = error instanceof ApiError ? error.requestId : null;

    if (status === 0) {
        return {
            title: 'Сервер недоступен',
            text:
                error.message ||
                'Не удалось связаться с сервером BookNest. Проверьте подключение и нажмите «Повторить».',
            requestId,
        };
    }

    if (status === 404) {
        return {
            title: 'Запись не найдена (404)',
            text: error.message || 'Запрашиваемая запись не существует.',
            requestId,
        };
    }

    if (status === 403) {
        return {
            title: 'Доступ запрещён (403)',
            text: error.message || 'У вашей учётной записи недостаточно прав.',
            requestId,
        };
    }

    if (status >= 500) {
        return {
            title: `Ошибка сервера (${status})`,
            text: error.message || 'На сервере произошёл сбой. Попробуйте повторить позже.',
            requestId,
        };
    }

    return {
        title: `Ошибка запроса (${status})`,
        text: error.message || 'Попробуйте повторить запрос.',
        requestId,
    };
}

export function ErrorBox({
    error,
    onRetry,
    secondaryActionLabel,
    onSecondaryAction,
}: ErrorBoxProps) {
    const { title, text, requestId } = resolveErrorMessage(error);

    return (
        <div className="state-box error-state" role="alert">
            <p className="state-title">{title}</p>
            <p className="state-text">{text}</p>
            {requestId && (
                <p className="form-hint">
                    Идентификатор запроса: <code>{requestId}</code>
                </p>
            )}
            <div className="book-details-actions">
                <Button variant="primary" onClick={onRetry}>
                    Повторить
                </Button>
                {secondaryActionLabel && onSecondaryAction && (
                    <Button variant="secondary" onClick={onSecondaryAction}>
                        {secondaryActionLabel}
                    </Button>
                )}
            </div>
        </div>
    );
}
