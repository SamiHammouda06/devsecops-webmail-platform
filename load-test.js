import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  vus: 100,          // 100 utilisateurs virtuels simultanés
  duration: '1m',    // pendant 1 minute
};

export default function () {
  http.get('http://localhost/app/'); // On attaque l'application vulnérable
  sleep(0.1);
}
