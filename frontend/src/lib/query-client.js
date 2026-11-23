import { QueryClient } from '@tanstack/react-query';


export const queryClientInstance = new QueryClient({
	defaultOptions: {
		queries: {
			// Performance optimizations
			staleTime: 5 * 60 * 1000,      // 5 minutes - data is fresh
			gcTime: 10 * 60 * 1000,        // 10 minutes - cache time (renamed from cacheTime)
			refetchOnWindowFocus: false,    // Disable auto-refetch on window focus
			refetchOnReconnect: true,       // Refetch when connection restored
			retry: 1,                       // Only 1 retry on failure
			retryDelay: 1000,               // 1 second between retries
		},
		mutations: {
			retry: 1,
		},
	},
});