/**
 * Reusable Button component.
 */

import './Button.css';

function Button({
    children,
    variant = 'primary',
    size = 'md',
    icon,
    iconOnly = false,
    disabled = false,
    loading = false,
    className = '',
    onClick,
    ...props
}) {
    const classes = [
        'btn',
        `btn-${variant}`,
        size !== 'md' && `btn-${size}`,
        iconOnly && 'btn-icon',
        loading && 'btn-loading',
        className,
    ].filter(Boolean).join(' ');

    return (
        <button
            className={classes}
            disabled={disabled || loading}
            onClick={onClick}
            {...props}
        >
            {loading ? (
                <span className="spinner" />
            ) : (
                <>
                    {icon && <span className="btn-icon-wrapper">{icon}</span>}
                    {!iconOnly && children}
                </>
            )}
        </button>
    );
}

export default Button;
