export const hosted = import.meta.env.VITE_HOSTED_MODE === 'true'
export const entryPath = hosted ? '/login' : '/demo'
