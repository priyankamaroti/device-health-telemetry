import {
  ApplicationConfig, provideBrowserGlobalErrorListeners, provideZoneChangeDetection,
} from '@angular/core';
import { provideIonicAngular } from '@ionic/angular/standalone';
import { environment } from '../environments/environment';
import { DemoSource } from './data/demo-source';
import { FirestoreSource } from './data/firestore-source';
import { TelemetrySource } from './data/telemetry-source';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideIonicAngular({ mode: 'md' }),
    {
      provide: TelemetrySource,
      useClass: environment.dataSource === 'demo' ? DemoSource : FirestoreSource,
    },
  ],
};
