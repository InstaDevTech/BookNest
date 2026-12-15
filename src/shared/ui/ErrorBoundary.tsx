import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Button } from './Button.js';

interface ErrorBoundaryProps {
    children: ReactNode;
}

interface ErrorBoundaryState {
    hasError: boolean;
    message: string;
}

/** Перехватывает непредвиденные сбои рендеринга React и показывает экран восстановления */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
    public override state: ErrorBoundaryState = {
        hasError: false,
        message: '',
    };

    public static getDerivedStateFromError(error: Error): ErrorBoundaryState {
        return {
            hasError: true,
            message: error.message || 'Произошёл непредвиденный сбой интерфейса.',
        };
    }

    public override componentDidCatch(error: Error, info: ErrorInfo): void {
        console.error('ErrorBoundary caught error:', error, info.componentStack);
    }

    private handleReset = (): void => {
        this.setState({ hasError: false, message: '' });
    };

    public override render(): ReactNode {
        if (this.state.hasError) {
            return (
                <div className="state-box error-state" role="alert">
                    <h1 className="state-title">Что-то пошло не так</h1>
                    <p className="state-text">{this.state.message}</p>
                    <div className="book-details-actions">
                        <Button variant="primary" onClick={this.handleReset}>
                            Попробовать снова
                        </Button>
                        <Button
                            variant="secondary"
                            onClick={() => {
                                this.handleReset();
                                window.location.assign('/books');
                            }}
                        >
                            Вернуться в каталог
                        </Button>
                    </div>
                </div>
            );
        }
        return this.props.children;
    }
}
