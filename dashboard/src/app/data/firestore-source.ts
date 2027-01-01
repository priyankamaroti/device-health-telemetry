import { Injectable } from '@angular/core';
import { initializeApp } from 'firebase/app';
import {
  Query, collection, connectFirestoreEmulator, getFirestore, limit, onSnapshot, orderBy, query,
} from 'firebase/firestore';
import { Observable, map } from 'rxjs';
import { environment } from '../../environments/environment';
import { Anomaly, Reading } from './models';
import { ANOMALY_FEED_SIZE, HISTORY_SIZE, TelemetrySource } from './telemetry-source';

@Injectable()
export class FirestoreSource extends TelemetrySource {
  readonly label = environment.dataSource === 'emulator' ? 'Firestore emulator' : 'Live';
  private readonly db = getFirestore(initializeApp(environment.firebase));

  constructor() {
    super();
    if (environment.dataSource === 'emulator') {
      connectFirestoreEmulator(this.db, 'localhost', 8080);
    }
  }

  now(): number {
    return Date.now();
  }

  devices(): Observable<Reading[]> {
    return live<Reading>(query(collection(this.db, 'devices'), orderBy('deviceId')));
  }

  readings(deviceId: string): Observable<Reading[]> {
    // limit() keeps the newest rows, so sort newest first and then reverse.
    return live<Reading>(
      query(
        collection(this.db, 'devices', deviceId, 'readings'),
        orderBy('recordedAt', 'desc'),
        limit(HISTORY_SIZE),
      ),
    ).pipe(map((rows) => rows.reverse()));
  }

  anomalies(): Observable<Anomaly[]> {
    return live<Anomaly>(
      query(
        collection(this.db, 'anomalies'),
        orderBy('recordedAt', 'desc'),
        limit(ANOMALY_FEED_SIZE),
      ),
    );
  }
}

/**
 * Turn a Firestore listener into an Observable. onSnapshot returns its own
 * unsubscribe function, and returning that here stops the listener as soon as
 * nobody is subscribed. A forgotten listener keeps costing reads.
 */
function live<T>(q: Query): Observable<T[]> {
  return new Observable<T[]>((subscriber) =>
    onSnapshot(
      q,
      { includeMetadataChanges: true },
      (snapshot) => {
        // While offline, Firestore reports an empty cache. That means "not
        // known yet", which must not be shown as "there are no devices".
        if (snapshot.empty && snapshot.metadata.fromCache) return;
        subscriber.next(snapshot.docs.map((doc) => doc.data() as T));
      },
      (error) => subscriber.error(error),
    ),
  );
}
