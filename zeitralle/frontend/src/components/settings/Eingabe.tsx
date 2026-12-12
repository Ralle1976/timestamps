/**
 * Eingabe: label, input and optional hint - every field of the settings
 * page is built this way.
 */

import React from 'react';

export const INPUT_CLASS =
  'w-full rounded-lg border border-gray-300 px-4 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200';
export const LABEL_CLASS = 'mb-1 block text-sm font-medium text-gray-700';

interface EingabeProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hinweis?: string;
  /** Classes of the surrounding block, when the field spans several grid columns. */
  blockClass?: string;
}

export const Eingabe: React.FC<EingabeProps> = ({ id, label, hinweis, blockClass, ...input }) => (
  <div className={blockClass}>
    <label htmlFor={id} className={LABEL_CLASS}>
      {label}
    </label>
    <input id={id} {...input} className={INPUT_CLASS} />
    {hinweis && <p className="mt-1 text-xs text-gray-500">{hinweis}</p>}
  </div>
);
