import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { ConfigProvider, Modal } from 'antd';
import arEG from 'antd/locale/ar_EG';
import App from './App';
import './index.css';
import './styles/fleet-theme.css';

Modal.config({
  maskClosable: false,
  keyboard: false,
});

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(
  <React.StrictMode>
    <ConfigProvider locale={arEG}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ConfigProvider>
  </React.StrictMode>
);
