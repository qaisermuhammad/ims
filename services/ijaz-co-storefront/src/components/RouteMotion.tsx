'use client';

import type { ReactNode } from 'react';
import { motion, useReducedMotion } from 'framer-motion';

export function RouteMotion({ children }: { children: ReactNode }) {
  const reduceMotion = useReducedMotion();
  return <motion.div
    className="route-motion"
    initial={reduceMotion ? false : { opacity: 0, y: 12 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: reduceMotion ? 0 : 0.22, ease: [0.4, 0, 0.2, 1] }}
  >{children}</motion.div>;
}
