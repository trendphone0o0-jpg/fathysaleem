import { fetchAllPages, resolveApiBaseUrl } from './api';

describe('resolveApiBaseUrl', () => {
  it('uses the local Django server when localhost has a production API configured', () => {
    expect(resolveApiBaseUrl('localhost', 'https://api.example.com/api'))
      .toBe('http://127.0.0.1:8000/api');
  });

  it('uses the local network host for private-network deployments', () => {
    expect(resolveApiBaseUrl('192.168.1.24', 'https://api.example.com/api'))
      .toBe('http://192.168.1.24:8000/api');
  });

  it('keeps an explicitly configured local backend port', () => {
    expect(resolveApiBaseUrl('localhost', 'http://127.0.0.1:8001/api'))
      .toBe('http://127.0.0.1:8001/api');
  });

  it('keeps the configured API URL for hosted deployments', () => {
    expect(resolveApiBaseUrl('garage.example.com', 'https://api.example.com/api'))
      .toBe('https://api.example.com/api');
  });
});

describe('fetchAllPages', () => {
  it('retrieves and combines results from every page', async () => {
    const request = jest.fn()
      .mockResolvedValueOnce({
        data: { results: [1, 2], next: 'https://example.test/routes/?page=2' },
      })
      .mockResolvedValueOnce({
        data: { results: [3], next: null },
      });

    await expect(fetchAllPages(request, { status: 'active' })).resolves.toEqual([1, 2, 3]);
    expect(request).toHaveBeenNthCalledWith(1, { status: 'active', page: 1 });
    expect(request).toHaveBeenNthCalledWith(2, { status: 'active', page: 2 });
  });
});
