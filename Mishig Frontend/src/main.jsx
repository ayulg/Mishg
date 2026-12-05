import {createRoot} from 'react-dom/client';
import App from './App.jsx';
import {installExitRestoreGuard,registerExitCleanup} from './utils/quickExit.js';
import './index.css';
installExitRestoreGuard();
const root=createRoot(document.getElementById('root'));
registerExitCleanup(()=>root.unmount());
root.render(<App/>);
