import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        holy: {
          bg: 'var(--hh-bg)',
          elevated: 'var(--hh-bg-elevated)',
          panel: 'var(--hh-panel)',
          panelSoft: 'var(--hh-panel-soft)',
          panelHover: 'var(--hh-panel-hover)',
          border: 'var(--hh-border)',
          borderStrong: 'var(--hh-border-strong)',
          text: 'var(--hh-text)',
          muted: 'var(--hh-text-muted)',
          subtle: 'var(--hh-text-subtle)',
          coral: 'var(--hh-coral)',
          coralHover: 'var(--hh-coral-hover)',
          sand: 'var(--hh-sand)',
          success: 'var(--hh-success)',
          warning: 'var(--hh-warning)',
          danger: 'var(--hh-danger)',
        },
      },
      borderRadius: {
        holyXs: 'var(--hh-radius-xs)',
        holySm: 'var(--hh-radius-sm)',
        holyMd: 'var(--hh-radius-md)',
        holyLg: 'var(--hh-radius-lg)',
        holyXl: 'var(--hh-radius-xl)',
      },
      boxShadow: {
        holyPanel: 'var(--hh-shadow-panel)',
        holyControl: 'var(--hh-shadow-control)',
      },
      spacing: {
        holy1: 'var(--hh-space-1)',
        holy2: 'var(--hh-space-2)',
        holy3: 'var(--hh-space-3)',
        holy4: 'var(--hh-space-4)',
        holy5: 'var(--hh-space-5)',
        holy6: 'var(--hh-space-6)',
        holy8: 'var(--hh-space-8)',
      },
      zIndex: {
        topbar: 'var(--hh-z-topbar)',
        popover: 'var(--hh-z-popover)',
        modal: 'var(--hh-z-modal)',
      },
    },
  },
  plugins: [],
} satisfies Config
