export type DataSource = 'demo' | 'emulator' | 'firestore';

export const environment = {
  /**
   * demo      - replays public/demo-data.json. Needs no Firebase setup.
   * emulator  - Firestore emulator on localhost:8080.
   * firestore - the real Firebase project below.
   */
  dataSource: 'demo' as DataSource,

  // These values identify the project and are not secret. firestore.rules is
  // what protects the data.
  firebase: {
    apiKey: 'AIzaSyBHEwWgylAcoO0jMvGTFLJ4Rz3VaWmCXho',
    authDomain: 'device-health-a145e.firebaseapp.com',
    projectId: 'device-health-a145e',
    appId: '1:1053795026944:web:031cc056f6b44a76f830e5',
  },
};
