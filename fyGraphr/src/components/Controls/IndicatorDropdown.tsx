import { useState, useRef, useEffect, useMemo } from 'react';
import type { IndicatorType } from '../../types';
import { INDICATOR_REGISTRY } from '../../types';
import styles from './IndicatorDropdown.module.css';

interface IndicatorDropdownProps {
  onIndicatorAdd: (type: IndicatorType) => void;
  disabled?: boolean;
}

export function IndicatorDropdown({ onIndicatorAdd, disabled }: IndicatorDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const dropdownRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Filtrar indicadores por busqueda
  const filteredIndicators = useMemo(() => {
    const term = searchTerm.toLowerCase().trim();
    if (!term) return INDICATOR_REGISTRY;

    return INDICATOR_REGISTRY.filter(
      (ind) =>
        ind.name.toLowerCase().includes(term) ||
        ind.shortName.toLowerCase().includes(term) ||
        ind.description.toLowerCase().includes(term)
    );
  }, [searchTerm]);

  // Cerrar al hacer click fuera
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
        setSearchTerm('');
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Focus en el input cuando se abre
  useEffect(() => {
    if (isOpen && inputRef.current) {
      inputRef.current.focus();
    }
  }, [isOpen]);

  const handleSelect = (type: IndicatorType) => {
    onIndicatorAdd(type);
    setIsOpen(false);
    setSearchTerm('');
  };

  return (
    <div ref={dropdownRef} className={styles.container}>
      <button
        className={styles.trigger}
        onClick={() => setIsOpen(!isOpen)}
        disabled={disabled}
      >
        <span>Indicadores</span>
        <svg
          className={`${styles.chevron} ${isOpen ? styles.chevronOpen : ''}`}
          width="12"
          height="12"
          viewBox="0 0 12 12"
          fill="none"
        >
          <path
            d="M3 4.5L6 7.5L9 4.5"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>

      {isOpen && (
        <div className={styles.dropdown}>
          <div className={styles.searchContainer}>
            <svg
              className={styles.searchIcon}
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <circle cx="11" cy="11" r="8" />
              <path d="M21 21l-4.35-4.35" />
            </svg>
            <input
              ref={inputRef}
              type="text"
              placeholder="Buscar indicador..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className={styles.searchInput}
            />
          </div>

          <div className={styles.list}>
            {filteredIndicators.length === 0 ? (
              <div className={styles.empty}>
                No se encontraron indicadores
              </div>
            ) : (
              filteredIndicators.map((ind) => (
                <button
                  key={ind.type}
                  className={styles.item}
                  onClick={() => handleSelect(ind.type)}
                >
                  <div className={styles.itemInfo}>
                    <span className={styles.itemName}>{ind.name}</span>
                    <span className={styles.itemShort}>{ind.shortName}</span>
                  </div>
                  <span
                    className={`${styles.badge} ${
                      ind.location === 'overlay' ? styles.badgeOverlay : styles.badgePanel
                    }`}
                  >
                    {ind.location === 'overlay' ? 'Overlay' : 'Panel'}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
