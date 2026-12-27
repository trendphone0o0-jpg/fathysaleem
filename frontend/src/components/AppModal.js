import React from 'react';
import { Modal as AntdModal } from 'antd';

const AppModal = (props) => (
  <AntdModal {...props} maskClosable={false} keyboard={false} />
);

Object.assign(AppModal, AntdModal);

export default AppModal;
