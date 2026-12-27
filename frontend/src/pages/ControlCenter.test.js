import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import ControlCenter from './ControlCenter';
import Vehicles from './Vehicles';
import { reportAPI, vehicleAPI, branchAPI, settingsAPI, authAPI } from '../services/api';

jest.mock('../services/api', () => ({
  reportAPI: {
    getControlCenter: jest.fn(),
  },
  vehicleAPI: {
    getVehicles: jest.fn(),
    updateVehicleStatus: jest.fn(),
  },
  branchAPI: {
    getBranches: jest.fn(),
  },
  authAPI: {
    getUsers: jest.fn().mockResolvedValue({ data: [] }),
  },
  settingsAPI: {
    getOilTypes: jest.fn(),
  },
}));

describe('ControlCenter page', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    authAPI.getUsers.mockResolvedValue({ data: [] });
    reportAPI.getControlCenter.mockResolvedValue({
      data: {
        kpis: {
          total_reports: 11,
          total_documents: 22,
          unread_notifications: 33,
          audit_events_24h: 44,
        },
        recent_notifications: [
          {
            id: 1,
            notification_type: 'journey_custody_settlement_due',
            title: 'تسوية عهدة غير متوازنة: J001-2026',
            message: 'مستحق للسائق. للسائق: 50.00 ج.م، على السائق: 0.00 ج.م.',
            read_at: null,
          },
        ],
        recent_audit: [
          { id: 1, action: 'تحديث', entity_type: 'journey', device: 'Chrome' },
        ],
      },
    });
  });

  test('renders the control center KPIs and recent activity', async () => {
    render(
      <MemoryRouter>
        <ControlCenter />
      </MemoryRouter>
    );

    await waitFor(() => expect(reportAPI.getControlCenter).toHaveBeenCalledTimes(1), { timeout: 3000 });
    await waitFor(() => expect(screen.getByText(/لوحة التحكم المركزية/i)).toBeInTheDocument(), { timeout: 3000 });
    await waitFor(() => expect(screen.getByText('11')).toBeInTheDocument(), { timeout: 3000 });
    expect(screen.getByText(/التنبيهات غير المقروءة/i)).toBeInTheDocument();
    expect(screen.getByText(/النشاط الأخير/i)).toBeInTheDocument();
    expect(screen.getByText(/تسوية عهدة غير متوازنة/i)).toBeInTheDocument();
  });

  test('vehicle cards display the status only and do not expose finish actions', async () => {
    vehicleAPI.getVehicles.mockResolvedValue({
      data: [{
        id: 1,
        plate_number: 'ب 100',
        make: 'HINO',
        model: '500',
        trailer_plate: 'T360-1',
        year: 2022,
        current_mileage: 12000,
        status: 'in_garage',
        branch: 1,
        branch_name: 'الفرع الرئيسي',
        vehicle_type: 'شاحنة نقل',
      }],
    });
    branchAPI.getBranches.mockResolvedValue({ data: [{ id: 1, name: 'الفرع الرئيسي' }] });
    settingsAPI.getOilTypes.mockResolvedValue({ data: [] });

    render(
      <MemoryRouter>
        <Vehicles user={{}} />
      </MemoryRouter>
    );

    await waitFor(() => expect(vehicleAPI.getVehicles).toHaveBeenCalledTimes(1), { timeout: 3000 });
    expect(await screen.findByText('ب 100')).toBeInTheDocument();
    expect(screen.getAllByText(/في الجراج/i).length).toBeGreaterThan(0);
    expect(screen.getByText('T360-1')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /الجراج/i })).not.toBeInTheDocument();
  });
});
