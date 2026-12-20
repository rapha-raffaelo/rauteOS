import React from 'react';
import './AssetTopicPicker.css';

export function assetTopicIds(topics, defaultTopicId){
 return topics.some(topic=>Number(topic.id)===Number(defaultTopicId))?[Number(defaultTopicId)]:[];
}

export function AssetTopicContext({topics,selected}){
 const topic=topics.find(topic=>Number(topic.id)===selected[0]);
 return <section className="asset-topic-context" aria-label="Thema für dieses Asset">
  <strong>Thema für dieses Asset</strong>
  {topic?<><p>{topic.title}</p><small>Dieses Asset basiert ausschließlich auf diesem Thema. Für ein anderes Thema öffne dessen Themenkarte.</small></>
   :<p>Aktiviere zuerst dieses Thema, um ein Asset daraus zu entwickeln.</p>}
 </section>;
}
