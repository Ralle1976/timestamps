/**
 * Utility function for merging Tailwind CSS classes
 * Uses clsx and tailwind-merge for optimal class merging
 */

import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
